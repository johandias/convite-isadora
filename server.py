import http.server
import socketserver
import os
import json
import uuid
from urllib.parse import urlparse, parse_qs, unquote

http.server.SimpleHTTPRequestHandler.extensions_map.update({
    '.avif': 'image/avif',
    '.webp': 'image/webp',
})


def _load_dotenv(path='.env'):
    """Carrega KEY=VALUE de um .env para o ambiente, sem sobrescrever o que ja existe."""
    if not os.path.exists(path):
        return
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            for raw in handle:
                line = raw.strip()
                if not line or line.startswith('#') or '=' not in line:
                    continue
                key, _, value = line.partition('=')
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except Exception as e:
        print('[dotenv] Nao foi possivel ler', path, '->', e)


_load_dotenv()

DATABASE_URL = os.environ.get('DATABASE_URL', '').strip()
_DB_WARNED = False

# Video do convite: o admin sobe um arquivo novo e ele substitui este.
VIDEO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets', 'video')
VIDEO_NAME = 'convite-video.mp4'
MAX_VIDEO_BYTES = 120 * 1024 * 1024


def _parse_database_url(url):
    """Converte postgresql://user:senha@host:porta/banco nos kwargs do pg8000."""
    parsed = urlparse(url)
    if parsed.scheme not in ('postgres', 'postgresql'):
        raise ValueError("DATABASE_URL deve comecar com postgresql://")
    if not parsed.hostname or not parsed.username:
        raise ValueError("DATABASE_URL sem host ou usuario")
    return {
        'user': unquote(parsed.username),
        'password': unquote(parsed.password) if parsed.password else None,
        'host': parsed.hostname,
        'port': parsed.port or 5432,
        'database': (parsed.path or '/postgres').lstrip('/') or 'postgres',
    }


def get_db():
    """Abre uma conexao com o Postgres do Supabase. Retorna None se nao der."""
    global _DB_WARNED
    if not DATABASE_URL:
        if not _DB_WARNED:
            print('[DB] DATABASE_URL nao definida. A API responde vazio e o site cai no fallback de js/config.js.')
            print('[DB] Copie .env.example para .env e preencha a string de conexao do Supabase.')
            _DB_WARNED = True
        return None
    try:
        import pg8000.native
        params = _parse_database_url(DATABASE_URL)
        return pg8000.native.Connection(
            ssl_context=True,
            timeout=10,
            **params
        )
    except Exception as e:
        print("[DB Connection Error]", e)
        return None

class ConviteHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        request_path = urlparse(self.path).path.replace('\\', '/')
        if request_path.startswith('/assets/isadora/book/'):
            self.send_header('Cache-Control', 'public, max-age=31536000, immutable')
        else:
            self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Expires', '0')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def send_json(self, status, payload):
        response = json.dumps(payload, default=str).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def _check_admin(self):
        """Confere a senha do admin enviada no cabecalho X-Admin-Password."""
        sent = self.headers.get('X-Admin-Password', '')
        db = get_db()
        expected = None
        if db:
            try:
                rows = db.run("SELECT admin_password FROM public.event_info WHERE id = 'main';")
                if rows:
                    expected = rows[0][0]
                db.close()
            except Exception as e:
                print("[Admin Check Error]", e)
        if not expected:
            return False
        return sent == expected

    def _handle_video_upload(self, content_length):
        """Substitui assets/video/convite-video.mp4 pelo arquivo enviado.

        Corpo da requisicao = bytes do video. Senha vai no X-Admin-Password.
        Grava num arquivo temporario e so entao troca o definitivo, para um
        upload interrompido nao deixar o convite sem video.
        """
        if not self._check_admin():
            # Drena o corpo para nao sujar a proxima requisicao na mesma conexao.
            self._drain(content_length)
            return self.send_json(401, {"success": False, "error": "Senha de admin invalida."})

        if content_length <= 0:
            return self.send_json(400, {"success": False, "error": "Envio vazio."})
        if content_length > MAX_VIDEO_BYTES:
            self._drain(content_length)
            return self.send_json(413, {
                "success": False,
                "error": "Video acima de %d MB." % (MAX_VIDEO_BYTES // (1024 * 1024))
            })

        destino = os.path.join(VIDEO_DIR, VIDEO_NAME)
        temporario = destino + '.parcial'
        try:
            os.makedirs(VIDEO_DIR, exist_ok=True)
            restante = content_length
            with open(temporario, 'wb') as saida:
                while restante > 0:
                    pedaco = self.rfile.read(min(1024 * 256, restante))
                    if not pedaco:
                        raise IOError("Conexao interrompida durante o envio.")
                    saida.write(pedaco)
                    restante -= len(pedaco)
            os.replace(temporario, destino)
        except Exception as e:
            if os.path.exists(temporario):
                try:
                    os.remove(temporario)
                except OSError:
                    pass
            print("[Video Upload Error]", e)
            return self.send_json(500, {"success": False, "error": str(e)})

        return self.send_json(200, {
            "success": True,
            "url": 'assets/video/' + VIDEO_NAME,
            "bytes": content_length
        })

    def _drain(self, content_length):
        """Le e descarta o corpo de uma requisicao recusada."""
        restante = content_length
        while restante > 0:
            pedaco = self.rfile.read(min(1024 * 256, restante))
            if not pedaco:
                break
            restante -= len(pedaco)

    def do_POST(self):
        parsed = urlparse(self.path)
        content_length = int(self.headers.get('Content-Length', 0))

        # Troca do video do convite (admin). Tratado antes de tudo porque o
        # corpo e binario e nao sobrevive ao decode utf-8 abaixo.
        if parsed.path == '/api/video':
            return self._handle_video_upload(content_length)

        post_data = self.rfile.read(content_length).decode('utf-8') if content_length > 0 else '{}'

        try:
            data = json.loads(post_data)
        except Exception:
            data = {}

        # 1. Enviar Confirmação de Presença (RSVP)
        if parsed.path == '/api/rsvp':
            db = get_db()
            if db:
                try:
                    name = data.get('nome', '').strip()
                    phone = data.get('telefone', '').strip()
                    attendance = data.get('presenca', 'sim')
                    adults = int(data.get('adultos', 1))
                    kids = int(data.get('criancas', 0))
                    msg = data.get('mensagem', '')
                    db.run(
                        "INSERT INTO public.rsvps (guest_name, guest_phone, attendance, adults, kids, message) VALUES (:name, :phone, :att, :adults, :kids, :msg)",
                        name=name, phone=phone, att=attendance, adults=adults, kids=kids, msg=msg
                    )
                    db.close()
                except Exception as e:
                    print("[RSVP Insert Error]", e)
            return self.send_json(200, {"success": True, "saved": "database"})

        # 2. Contribuição Pix de Presente
        elif parsed.path == '/api/gifts/contribute':
            db = get_db()
            if db:
                try:
                    gift_id = data.get('giftId', '').strip()
                    name = data.get('nome', '').strip()
                    phone = data.get('telefone', '').strip()
                    amount = float(data.get('valor', 0))
                    msg = data.get('mensagem', '')
                    receipt = data.get('comprovante', '')
                    db.run(
                        "INSERT INTO public.gift_contributions (gift_id, guest_name, guest_phone, amount, message, receipt_url, status) VALUES (:gift_id, :name, :phone, :amount, :msg, :receipt, 'pendente')",
                        gift_id=gift_id, name=name, phone=phone, amount=amount, msg=msg, receipt=receipt
                    )
                    # Atualiza valor arrecadado no presente
                    db.run(
                        "UPDATE public.gifts SET arrecadado = COALESCE(arrecadado, 0) + :amount, updated_at = NOW() WHERE id = :gift_id",
                        amount=amount, gift_id=gift_id
                    )
                    db.close()
                except Exception as e:
                    print("[Gift Contribution Error]", e)
            return self.send_json(200, {"success": True, "saved": "database"})

        # 3. Reserva de Presente Unitário
        elif parsed.path == '/api/gifts/reserve':
            gift_id = data.get('giftId', '').strip()
            name = data.get('nome', '').strip()
            phone = data.get('telefone', '').strip()
            today = data.get('data', '')

            if not gift_id or not name:
                return self.send_json(400, {"success": False, "error": "Informe o presente e o seu nome."})

            db = get_db()
            if not db:
                return self.send_json(503, {"success": False, "error": "Banco indisponivel no momento."})

            try:
                # Varias pessoas podem levar o mesmo presente, entao cada
                # confirmacao vira uma linha propria em vez de sobrescrever a
                # anterior. gifts.reservado_* guarda so a confirmacao mais
                # recente, para compatibilidade com quem ja lia esse campo.
                db.run(
                    "INSERT INTO public.gift_reservations (gift_id, guest_name, guest_phone, status) VALUES (:gift_id, :name, :phone, 'reservado')",
                    gift_id=gift_id, name=name, phone=phone
                )
                db.run(
                    "UPDATE public.gifts SET status = 'reservado', reservado_nome = :name, reservado_telefone = :phone, reservado_data = :today, updated_at = NOW() WHERE id = :gift_id",
                    name=name, phone=phone, today=today, gift_id=gift_id
                )
                rows = db.run(
                    "SELECT id, guest_name, guest_phone, created_at FROM public.gift_reservations WHERE gift_id = :gift_id ORDER BY created_at ASC;",
                    gift_id=gift_id
                )
                compradores = [
                    {"id": str(r[0]), "nome": r[1], "telefone": r[2],
                     "data": r[3].isoformat() if r[3] else None}
                    for r in rows
                ]
                db.close()
                return self.send_json(200, {"success": True, "saved": "database", "compradores": compradores})
            except Exception as e:
                print("[Gift Reservation Error]", e)
                return self.send_json(500, {"success": False, "error": str(e)})

        # 4. Criar ou Atualizar Presente (Admin)
        elif parsed.path == '/api/gifts':
            db = get_db()
            if db:
                try:
                    gift_id = data.get('id', '').strip() or f"gift-{uuid.uuid4().hex[:8]}"
                    titulo = data.get('titulo', '').strip()
                    descricao = data.get('descricao', '').strip()
                    categoria = data.get('categoria', 'Geral').strip()
                    tipo = data.get('tipo', 'pessoal').strip()
                    imagem = data.get('imagem', '').strip()
                    link_loja = data.get('linkLoja', '').strip()
                    valor_total = float(data.get('valorTotal', 0))
                    valor_cota = float(data.get('valorCota', 50))
                    arrecadado = float(data.get('arrecadado', 0))
                    status = data.get('status', 'disponivel')

                    db.run("""
                        INSERT INTO public.gifts (id, titulo, descricao, categoria, tipo, imagem, link_loja, valor_total, valor_cota, arrecadado, status, updated_at)
                        VALUES (:id, :tit, :desc, :cat, :tipo, :img, :link, :vt, :vc, :arrec, :st, NOW())
                        ON CONFLICT (id) DO UPDATE SET
                            titulo = EXCLUDED.titulo,
                            descricao = EXCLUDED.descricao,
                            categoria = EXCLUDED.categoria,
                            tipo = EXCLUDED.tipo,
                            imagem = EXCLUDED.imagem,
                            link_loja = EXCLUDED.link_loja,
                            valor_total = EXCLUDED.valor_total,
                            valor_cota = EXCLUDED.valor_cota,
                            status = EXCLUDED.status,
                            updated_at = NOW();
                    """, id=gift_id, tit=titulo, desc=descricao, cat=categoria, tipo=tipo, img=imagem, link=link_loja, vt=valor_total, vc=valor_cota, arrec=arrecadado, st=status)
                    db.close()
                except Exception as e:
                    print("[Gift Upsert Error]", e)
                    return self.send_json(500, {"success": False, "error": str(e)})
            return self.send_json(200, {"success": True, "saved": "database"})

        # 5. Atualizar Localização da Festa (Admin)
        elif parsed.path == '/api/location':
            db = get_db()
            if db:
                try:
                    db.run("""
                        UPDATE public.event_location SET
                            venue_name = :vname,
                            address = :addr,
                            neighborhood = :neigh,
                            city = :city,
                            state = :state,
                            zip_code = :zip,
                            reference = :ref,
                            google_maps_url = :gmaps,
                            waze_url = :waze,
                            uber_url = :uber,
                            map_embed_url = :embed,
                            updated_at = NOW()
                        WHERE id = 'main';
                    """,
                        vname=data.get('nome', '').strip(),
                        addr=data.get('endereco', '').strip(),
                        neigh=data.get('bairro', '').strip(),
                        city=data.get('cidade', '').strip(),
                        state=data.get('estado', '').strip(),
                        zip=data.get('cep', '').strip(),
                        ref=data.get('referencia', '').strip(),
                        gmaps=data.get('googleMapsUrl', '').strip(),
                        waze=data.get('wazeUrl', '').strip(),
                        uber=data.get('uberUrl', '').strip(),
                        embed=data.get('mapEmbedUrl', '').strip()
                    )
                    db.close()
                except Exception as e:
                    print("[Location Update Error]", e)
                    return self.send_json(500, {"success": False, "error": str(e)})
            return self.send_json(200, {"success": True, "saved": "database"})

        # 6. Atualizar Informações do Evento & Pix (Admin)
        elif parsed.path == '/api/info':
            db = get_db()
            if db:
                try:
                    db.run("""
                        UPDATE public.event_info SET
                            child_name = :cname,
                            child_full_name = :cfullname,
                            age_title = :age,
                            theme = :theme,
                            event_date = :edate,
                            event_weekday = :weekday,
                            event_time = :etime,
                            event_full_date_text = :fulltext,
                            rsvp_deadline = :deadline,
                            whatsapp_contact = :wpp,
                            pix_key = :pixkey,
                            pix_key_type = :pixtype,
                            pix_beneficiary = :pixben,
                            pix_bank = :pixbank,
                            updated_at = NOW()
                        WHERE id = 'main';
                    """,
                        cname=data.get('nome', '').strip(),
                        cfullname=data.get('nomeCompleto', '').strip(),
                        age=data.get('idade', '').strip(),
                        theme=data.get('tema', '').strip(),
                        edate=data.get('data', '').strip(),
                        weekday=data.get('diaDaSemana', '').strip(),
                        etime=data.get('horario', '').strip(),
                        fulltext=data.get('dataTextoCompleto', '').strip(),
                        deadline=data.get('dataLimiteRsvp', '').strip(),
                        wpp=data.get('whatsapp', '').strip(),
                        pixkey=data.get('chavePix', '').strip(),
                        pixtype=data.get('tipoChavePix', '').strip(),
                        pixben=data.get('titularPix', '').strip(),
                        pixbank=data.get('bancoPix', '').strip()
                    )
                    db.close()
                except Exception as e:
                    print("[Info Update Error]", e)
                    return self.send_json(500, {"success": False, "error": str(e)})
            return self.send_json(200, {"success": True, "saved": "database"})

        # 7. Login / Verificação de Senha do Admin
        elif parsed.path == '/api/admin/verify':
            pwd = data.get('password', '').strip()
            db = get_db()
            is_valid = (pwd == 'isadora1ano') # padrão
            if db:
                try:
                    rows = db.run("SELECT admin_password FROM public.event_info WHERE id = 'main';")
                    if rows and rows[0][0]:
                        is_valid = (pwd == rows[0][0])
                    db.close()
                except Exception as e:
                    print("[Admin Verify Error]", e)
            return self.send_json(200, {"valid": is_valid})

        super().do_POST()

    def do_GET(self):
        parsed = urlparse(self.path)

        # 1. Obter Lista de Confirmações (RSVP)
        if parsed.path == '/api/rsvps':
            db = get_db()
            items = []
            if db:
                try:
                    rows = db.run("SELECT guest_name, guest_phone, attendance, adults, kids, message, created_at FROM public.rsvps ORDER BY created_at DESC;")
                    items = [
                        {
                            "nome": r[0],
                            "telefone": r[1],
                            "presenca": r[2],
                            "adultos": r[3],
                            "criancas": r[4],
                            "mensagem": r[5],
                            "data": r[6].isoformat() if r[6] else None
                        }
                        for r in rows
                    ]
                    db.close()
                except Exception as e:
                    print("[RSVP Fetch Error]", e)
            return self.send_json(200, {"success": True, "count": len(items), "rsvps": items})

        # 2. Obter Lista de Presentes do Banco
        elif parsed.path == '/api/gifts':
            db = get_db()
            items = []
            if db:
                try:
                    rows = db.run("SELECT id, titulo, descricao, categoria, tipo, imagem, link_loja, valor_total, valor_cota, arrecadado, status, reservado_nome, reservado_telefone, reservado_data FROM public.gifts ORDER BY created_at ASC;")
                    # Busca contribuições para cada presente
                    contrib_rows = db.run("SELECT gift_id, guest_name, amount, message, created_at, receipt_url FROM public.gift_contributions ORDER BY created_at DESC;")
                    contrib_map = {}
                    for c in contrib_rows:
                        gid = c[0]
                        if gid not in contrib_map:
                            contrib_map[gid] = []
                        contrib_map[gid].append({
                            "nome": c[1],
                            "valor": float(c[2]) if c[2] else 0,
                            "mensagem": c[3],
                            "data": c[4].isoformat() if c[4] else None,
                            "comprovante": c[5]
                        })

                    # Quem ja confirmou que vai levar cada presente. Mais de uma
                    # pessoa pode confirmar o mesmo item, entao e uma lista.
                    res_rows = db.run("SELECT id, gift_id, guest_name, guest_phone, created_at FROM public.gift_reservations ORDER BY created_at ASC;")
                    res_map = {}
                    for r in res_rows:
                        res_map.setdefault(r[1], []).append({
                            "id": str(r[0]),
                            "nome": r[2],
                            "telefone": r[3],
                            "data": r[4].isoformat() if r[4] else None
                        })

                    items = [
                        {
                            "id": r[0],
                            "titulo": r[1],
                            "descricao": r[2],
                            "categoria": r[3],
                            "tipo": r[4],
                            "imagem": r[5],
                            "linkLoja": r[6],
                            "valorTotal": float(r[7]) if r[7] else 0,
                            "valorCota": float(r[8]) if r[8] else 50,
                            "arrecadado": float(r[9]) if r[9] else 0,
                            "status": r[10],
                            "reservadoPor": {
                                "nome": r[11],
                                "telefone": r[12],
                                "data": r[13]
                            } if r[11] else None,
                            "compradores": res_map.get(r[0], []),
                            "contribuicoes": contrib_map.get(r[0], [])
                        }
                        for r in rows
                    ]
                    db.close()
                except Exception as e:
                    print("[Gifts Fetch Error]", e)
            return self.send_json(200, {"success": True, "gifts": items})

        # 2b. Mural de novidades do painel: tudo que os convidados fizeram,
        # de varias tabelas, numa lista unica em ordem de tempo.
        elif parsed.path == '/api/activity':
            db = get_db()
            if not db:
                return self.send_json(200, {"success": True, "eventos": []})
            eventos = []
            try:
                consultas = [
                    ("rsvp", """
                        SELECT guest_name, attendance, adults, kids, message, created_at
                        FROM public.rsvps ORDER BY created_at DESC LIMIT 60
                    """),
                    ("compra", """
                        SELECT r.guest_name, g.titulo, r.guest_phone, NULL, NULL, r.created_at
                        FROM public.gift_reservations r
                        LEFT JOIN public.gifts g ON g.id = r.gift_id
                        ORDER BY r.created_at DESC LIMIT 60
                    """),
                    ("pix", """
                        SELECT c.guest_name, g.titulo, c.amount, c.status, c.message, c.created_at
                        FROM public.gift_contributions c
                        LEFT JOIN public.gifts g ON g.id = c.gift_id
                        ORDER BY c.created_at DESC LIMIT 60
                    """),
                    ("recado", """
                        SELECT author_name, author_role, NULL, NULL, message, created_at
                        FROM public.guest_messages ORDER BY created_at DESC LIMIT 60
                    """),
                ]
                for tipo, sql in consultas:
                    for r in db.run(sql):
                        eventos.append({
                            "tipo": tipo,
                            "quem": r[0],
                            "sobre": str(r[1]) if r[1] is not None else None,
                            "valor": float(r[2]) if tipo == "pix" and r[2] is not None else (r[2] if r[2] is not None else None),
                            "extra": r[3],
                            "mensagem": r[4],
                            "quando": r[5].isoformat() if r[5] else None
                        })
                db.close()
            except Exception as e:
                print("[Activity Error]", e)
                return self.send_json(500, {"success": False, "error": str(e)})

            eventos.sort(key=lambda e: e["quando"] or "", reverse=True)
            return self.send_json(200, {"success": True, "eventos": eventos[:80]})

        # 3. Obter Localização da Festa
        elif parsed.path == '/api/location':
            db = get_db()
            loc = None
            if db:
                try:
                    rows = db.run("SELECT venue_name, address, neighborhood, city, state, zip_code, reference, google_maps_url, waze_url, uber_url, map_embed_url FROM public.event_location WHERE id = 'main';")
                    if rows:
                        r = rows[0]
                        loc = {
                            "nome": r[0],
                            "endereco": r[1],
                            "bairro": r[2],
                            "cidade": r[3],
                            "estado": r[4],
                            "cep": r[5],
                            "referencia": r[6],
                            "googleMapsUrl": r[7],
                            "wazeUrl": r[8],
                            "uberUrl": r[9],
                            "mapEmbedUrl": r[10]
                        }
                    db.close()
                except Exception as e:
                    print("[Location Fetch Error]", e)
            return self.send_json(200, {"success": True, "local": loc})

        # 4. Obter Configurações do Evento & Pix
        elif parsed.path == '/api/info':
            db = get_db()
            info = None
            if db:
                try:
                    rows = db.run("SELECT child_name, child_full_name, age_title, theme, event_date, event_weekday, event_time, event_full_date_text, rsvp_deadline, whatsapp_contact, pix_key, pix_key_type, pix_beneficiary, pix_bank FROM public.event_info WHERE id = 'main';")
                    if rows:
                        r = rows[0]
                        info = {
                            "nome": r[0],
                            "nomeCompleto": r[1],
                            "idade": r[2],
                            "tema": r[3],
                            "data": r[4],
                            "diaDaSemana": r[5],
                            "horario": r[6],
                            "dataTextoCompleto": r[7],
                            "dataLimiteRsvp": r[8],
                            "whatsapp": r[9],
                            "chavePix": r[10],
                            "tipoChavePix": r[11],
                            "titularPix": r[12],
                            "bancoPix": r[13]
                        }
                    db.close()
                except Exception as e:
                    print("[Info Fetch Error]", e)
            return self.send_json(200, {"success": True, "info": info})

        super().do_GET()

    def do_DELETE(self):
        parsed = urlparse(self.path)

        # Remover a confirmacao de compra de um convidado (correcao pelo admin).
        # Vem antes de /api/gifts porque aquele teste usa startswith.
        if parsed.path == '/api/gifts/reserve':
            res_id = parse_qs(parsed.query).get('id', [None])[0]
            if not res_id:
                return self.send_json(400, {"success": False, "error": "Informe o id da confirmacao."})
            db = get_db()
            if not db:
                return self.send_json(503, {"success": False, "error": "Banco indisponivel no momento."})
            try:
                db.run("DELETE FROM public.gift_reservations WHERE id = CAST(:id AS uuid)", id=res_id)
                db.close()
                return self.send_json(200, {"success": True, "deleted": res_id})
            except Exception as e:
                print("[Reservation Delete Error]", e)
                return self.send_json(500, {"success": False, "error": str(e)})

        if parsed.path.startswith('/api/gifts'):
            query = parse_qs(parsed.query)
            gift_id = query.get('id', [None])[0]
            if gift_id:
                db = get_db()
                if db:
                    try:
                        db.run("DELETE FROM public.gifts WHERE id = :id", id=gift_id)
                        db.close()
                    except Exception as e:
                        print("[Gift Delete Error]", e)
                        return self.send_json(500, {"success": False, "error": str(e)})
            return self.send_json(200, {"success": True, "deleted": gift_id})
        self.send_response(404)
        self.end_headers()

class ThreadedHTTPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True

PORT = 8000
os.chdir(os.path.dirname(os.path.abspath(__file__)))

if __name__ == '__main__':
    with ThreadedHTTPServer(("", PORT), ConviteHTTPRequestHandler) as httpd:
        print(f"Servidor ativo em http://localhost:{PORT} com conexao Supabase PostgreSQL integrada.")
        httpd.serve_forever()
