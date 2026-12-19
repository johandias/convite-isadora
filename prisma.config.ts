import { defineConfig } from "prisma/config";

export default defineConfig({
  schema: "prisma/schema.prisma",
  datasource: {
    // Sem fallback: a string de conexao vem do .env, nunca do codigo versionado.
    url: process.env.DATABASE_URL!,
  },
});
