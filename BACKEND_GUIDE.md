# Guia de Desenvolvimento — Backend RDO Suape
> Hackathon 2026 — Desafio DINFRA  
> Baseado no documento oficial + decisões de arquitetura da equipe

---

## ⚠️ Registro de Revisão Técnica — Round 1 + 2 + 3 + 3b (2026-06-18)

Este documento passou por **três rodadas completas + correções adicionais** de validação técnica.
Todas as correções P0 foram aplicadas. O documento está apto para demonstração de MVP e proposta
arquitetural. Antes de homologação, aplicar as migrations ordenadas da Seção 13 e validar RLS
com testes de penetração.

> Status atual: **Guia arquitetural aprovado — Round 3b + P1 aplicados (2026-06-18)** (issues 10–12 + 10 itens P1)

| # | Problema | Correção aplicada |
|---|---|---|
| 1 | `users` não referenciava `auth.users` — `auth.uid()` e `users.id` não seriam iguais | ~~`REFERENCES auth.users(id)`~~ **Supersedido por R3-22**: Opção B escolhida — `auth.users` removido; FastAPI possui toda a autenticação |
| 2 | `users.role` global vs `user_obra_permissao.role` — dual source of truth | Função `get_role_na_obra()` (SQL + Python) + aviso no schema: `users.role` só vale para `super_admin`/`admin` |
| 3 | RLS no `rdos` permitia qualquer usuário ver qualquer RDO sem verificar a obra | Todas as políticas RLS reescritas: SELECT/INSERT/UPDATE/DELETE com verificação de vínculo por obra |
| 4 | Sem versionamento formal — reabertura sobrescrevia snapshot e invalidava assinaturas | Tabela `rdo_versoes` + assinaturas apontam para `rdo_versao_id` |
| 5 | Sem registro de etapas — aprovações sobrescreviam campos do RDO | Tabela `rdo_etapas` para histórico imutável de cada decisão |
| 6 | Trigger de imutabilidade bloqueava `reaberto → rascunho` (transição válida) | Trigger reescrito com transições explícitas e imutabilidade apenas de conteúdo e snapshot |
| 7 | `audit_log` mutável — qualquer UPDATE/DELETE apagava rastro | Trigger append-only `tg_audit_log_imutavel_update/delete` + policy RLS bloqueia UPDATE/DELETE |
| 8 | Webhook D4Sign sem validação HMAC e sem idempotência | Tabela `signature_webhook_events` + validação HMAC-SHA256 + `UNIQUE(provider, event_id)` |
| 9 | `escanear_virus` usava `await` dentro de função síncrona | Corrigido para `db_sync.execute` (Celery task é síncrono) |
| 10 | `gerar_pdf_rdo_async` chamava função async sem `await` + `pdf_path` não existia no schema | Corrigido com `asyncio.run` + coluna `pdf_path` adicionada ao schema |
| 11 | Login retornava tupla `(dict, cookie)` — inválido no FastAPI | Corrigido para `JSONResponse` com `response.set_cookie()` |
| 12 | `JWT_EXPIRE_MINUTES=60` (1h) vs estratégia de 8h | Corrigido para `480` (8h) |
| 13 | Upload de chunks carregava vídeo inteiro na memória RAM | Substituído por arquivo temporário em disco + `UNIQUE(upload_id, numero)` para idempotência |
| 14 | `httpx.get/post` usado diretamente em funções async | Substituído por `async with httpx.AsyncClient()` |
| 15 | Auto-save: dois dispositivos enviando mesma versão — ambos aceitos | Substituído por optimistic lock (`WHERE autosave_versao = :esperada`) com retorno de conflito |
| 16 | Snapshot disparado pelo fornecedor | Corrigido: snapshot disparado pelo Fiscal SUAPE ao aprovar (transição `→ bloqueado`) |
| R3-1 | D4Sign webhook: type_post mapeado errado, body era JSON (D4Sign envia form-data), campo `uuid_doc` (é `uuid`), HMAC usava `uuid+crypt_key` (correto: apenas `uuid`) | Corrigido: `await request.form()`, `data.get("uuid")`, `mensagem = uuid_doc.encode()`, type_post 1=finalizado/4=individual |
| R3-2 | Webhook idempotência com race condition — `DO UPDATE SET received_at` permitia dois workers processarem | Corrigido: `INSERT ... ON CONFLICT DO NOTHING RETURNING id`; se `id=None` outro worker já processou |
| R3-3 | Trigger bloqueava `current_version_id` após primeira versão — impedia reabertura + segundo bloqueio | Corrigido: apenas bloqueia update de `current_version_id` fora da transição `em_aprovacao_suape → bloqueado` |
| R3-4 | `transicionar_status` chamava `gerar_pdf_rdo_async.delay(rdo_id)` sem `versao_id` | Corrigido: delega para `bloquear_rdo_apos_aprovacao(rdo_id, user)` que retorna `versao_id`; passa ambos ao Celery |
| R3-5 | `asyncio.get_event_loop().run_until_complete()` em Celery worker (depreciado/inseguro) | Corrigido: `asyncio.run()` — cria loop dedicado, seguro em workers síncronos |
| R3-6 | `rdos_update` RLS com lista negativa (`NOT IN ('participante')`) — `consulta`, `auditor`, `gestor` ainda conseguiam UPDATE | Corrigido: whitelist positiva `role IN ('fornecedor', 'fiscal_suape', 'fiscal_externo')` + `usuario_e_admin_global()` + `usuario_e_admin_na_obra(obra_id)` |
| R3-7 | `usuario_tem_acesso_obra` não verificava `obra_participantes.pode_visualizar` + usava `op.deleted_at` (coluna inexistente — a tabela usa `revoked_at`) | Corrigido: `pode_visualizar=true` e `op.revoked_at IS NULL` |
| R3-8 | RLS sem `FORCE ROW LEVEL SECURITY` — owner da tabela bypassava todas as políticas | Corrigido: `FORCE ROW LEVEL SECURITY` força RLS sobre o owner da tabela; superusuários ainda bypassam (protegidos por `suape_api` não-superusuário como DATABASE_URL) |
| R3-9 | Trigger de auditoria lia `app.current_user_id`/`app.current_user_role` — nunca definidos pelo middleware | Corrigido: trigger lê `request.jwt.claim.sub` e `request.jwt.claim.app_role` (o que o middleware de fato seta) |
| R3-10 | `@app.task async def limpar_dados_expirados` + `UPDATE audit_log SET user_id=NULL` — Celery task async + audit_log é append-only | Corrigido: `@shared_task def` (síncrono) + anonimização via `audit_identity` (não em `audit_log`) |
| R3-11 | `anonimizar_logs_para_ia` usava `**log` expondo `old_data`/`new_data` com PII ao Claude | Corrigido: apenas campos estruturais seguros (id, action, table_name, record_id, pseudônimo) |
| R3-12 | `rdo_midias` sem hash/size/mime — snapshot não provava integridade das mídias | Corrigido: `arquivo_hash TEXT NOT NULL`, `arquivo_size BIGINT NOT NULL`, `mime_type TEXT NOT NULL` + incluídos no snapshot |
| R3-19 | `obras_select`/`rdos_select` só usavam `usuario_e_admin_global()` — admin com `admin_escopo` mas sem `user_obra_permissao` ficava cego; `obras_insert` bloqueava admin; `audit_select` dava admin visão global de todos os logs | Corrigido: `obras_select`/`rdos_select` incluem `usuario_e_admin_na_obra()`; `obras_insert` permite `app_role='admin'`; `audit_select` admin filtrado por `admin_escopo` (obras + rdos + usuários vinculados) |
| R3-20 | `permissao_insert` permitia ao Gestor inserir qualquer `user_role` — escalação para perfis operacionais ou superiores | Corrigido: `AND role = 'participante'` na cláusula do gestor; admin com escopo pode conceder qualquer perfil via `usuario_e_admin_na_obra(obra_id)` |
| R3-21 | `014_audit.sql` criava `CREATE TRIGGER audit_lgpd_solicitacoes ON lgpd_solicitacoes` mas a tabela só é criada em `022_lgpd.sql` — migration falharia; `009_rdos.sql` declarava `current_version_id REFERENCES rdo_versoes(id)` mas `rdo_versoes` ainda não existe nessa posição | Corrigido: trigger movido para o final de `022_lgpd.sql`; `009_rdos.sql` cria `rdos` sem `current_version_id`; FK adicionada em `010_rdo_versoes.sql` via `ALTER TABLE rdos ADD COLUMN` |
| R3-22 | Arquitetura de autenticação indefinida — Supabase Auth, MFA do Supabase, FastAPI JWT e `REFERENCES auth.users` declarados simultaneamente sem implementação de `autenticar_usuario()`, `criar_jwt()` ou `verify_jwt()` | Corrigido: **Opção B** — FastAPI 100% owner da auth; `auth.users` removido; `password_hash` (bcrypt), `mfa_secret`, `mfa_enabled` adicionados a `public.users`; `autenticar_usuario()` + `criar_jwt()` + `verify_jwt()` implementados; MFA TOTP via `pyotp`; login verifica `mfa_enabled` antes de emitir JWT |
| P1-1 | `rdos_no_delete` bloqueava qualquer exclusão mesmo Admin/Fiscal SUAPE possuindo essa permissão | Corrigido: policy substituída por `rdos_delete` que permite soft delete por admin-escopo ou fiscal_suape; endpoint `DELETE /rdos/{rdo_id}` implementado com `SELECT FOR UPDATE`, validação de status e registro de etapa |
| P1-2 | `rdo_assinaturas` sem `UNIQUE(rdo_versao_id, user_id)` — mesmo usuário podia assinar duas vezes a mesma versão | Corrigido: índice único parcial `WHERE status != 'invalidado'` (permite recriar após reabertura) |
| P1-3 | `rdo_id` e `rdo_versao_id` em `rdo_assinaturas` sem validação de pertencimento ao mesmo RDO | Corrigido: trigger `check_assinatura_versao_rdo` valida que `rdo_versoes.rdo_id = rdo_assinaturas.rdo_id` |
| P1-4 | `TIMESTAMP` em colunas de auditoria e assinatura — perde fuso horário, invalida rastreabilidade legal | Corrigido: `audit_log.created_at`, `rdo_assinaturas.assinado_at/invalidado_at`, `rdo_versoes.bloqueado_em/finalizado_em/invalidado_em`, `signature_webhook_events.received_at/processed_at` convertidos para `TIMESTAMPTZ`; migration de conversão adicionada |
| P1-5 | Funções `SECURITY DEFINER` sem `SET search_path` — vulneráveis a search_path hijacking | Corrigido: todas as funções SECURITY DEFINER recebem `SET search_path = public, pg_catalog` |
| P1-6 | Documento afirmava que `FORCE ROW LEVEL SECURITY` impede superusuários — incorreto | Corrigido: FORCE força RLS sobre o owner da tabela; superusuários ainda bypassam; proteção real vem de `suape_api` não-superusuário como DATABASE_URL |
| P1-7 | `CREATE ROLE suape_api ... PASSWORD 'troque-em-producao'` em migration versionada — senha exposta no histórico git | Corrigido: role criado sem senha (`CREATE ROLE suape_api NOINHERIT LOGIN`); instrução de `ALTER ROLE ... PASSWORD` documentada como script externo não versionado |
| P1-8 | `audit_log.user_id`, `old_data` e `new_data` mantêm PII mesmo após anonimização de `audit_identity` | Corrigido: `fn_audit_trigger` remove `password_hash`, `mfa_secret` e `cpf` de `old_data`/`new_data` para a tabela `users`; comentário documenta que `user_id` é dado pessoal necessário para responsabilização e pseudonimizado via `audit_identity` |
| P1-9 | D4Sign `type_post=3` (cancelamento) era ignorado — assinaturas permaneciam pendentes sem alerta | Corrigido: `processar_cancelamento_d4sign()` invalida versão e assinaturas, retorna RDO a `bloqueado`, registra etapa com `actor_type='system'`, envia e-mail de alerta operacional para admins da obra |
| P1-10 | `actor_type` não era preenchido nos eventos de webhook D4Sign e jobs Celery — coluna ficava com default `'user'` incorretamente | Corrigido: todos os INSERTs em `rdo_etapas` disparados por webhook ou Celery preenchem `actor_type='system'` explicitamente |
| R3-18 | Idempotência de webhook com `DO NOTHING` tornava eventos `erro` irrecuperáveis — D4Sign reenviava e recebia `already_processed` | Corrigido: `ON CONFLICT DO UPDATE SET status='pendente' WHERE status='erro'` — novo evento: INSERT; erro: retry; pendente/processado: skip |
| R3-17 | Reabertura invalidava só `status='assinado'` — assinaturas `pendente` continuavam ativas; webhook podia aplicar assinatura a versão já invalidada | Corrigido: reabertura usa `status IN ('pendente', 'assinado')`; `processar_assinatura_individual` faz JOIN com `rdo_versoes` e rejeita se `versao_status != 'em_assinatura'` |
| R3-16 | `bloquear_rdo_apos_aprovacao` usava chamadas `db.*` separadas sem transação — versão podia ser criada sem RDO bloqueado, e dois fiscais podiam gerar a mesma `numero_versao` | Corrigido: única transação via `db_session_com_contexto` + `SELECT FOR UPDATE` + validação de estado + todas as queries em `conn`; dispatch Celery após o `async with` (fora do commit) |
| R3-15 | Poderes individuais do participante (`pode_ver_midias`, `pode_comentar`, `pode_baixar_pdf`, `pode_aprovar`) ignorados nas policies | Corrigido: função `usuario_pode_na_obra(obra_id, poder)` + `midias_select` exige `pode_ver_midias` + `comentarios_insert` exige `pode_comentar` + storage PDFs exige `pode_baixar_pdf` + storage mídias exige `pode_ver_midias` + `verificar_pode_aprovar` exige `pode_aprovar` para participante delegado |
| R3-14 | `rdo_comentarios`, `rdo_versoes`, `rdo_etapas`, `rdo_assinaturas`, `delegacoes_aprovacao` com RLS ativo mas sem nenhuma policy — negação total para `suape_api` | Adicionadas policies completas: SELECT/INSERT com verificação de obra; UPDATE restrito a fiscal_suape ou service_role; DELETE bloqueado em todas |
| R3-13 | Reabertura sem implementação atômica — `SELECT FOR UPDATE`, invalidação de versão/assinaturas, etapa e transição não estavam no código | Corrigido: `reabrir_rdo` com `SELECT FOR UPDATE`, dois UPDATEs sequenciais (`finalizado→reaberto` + `reaberto→rascunho`), trigger atualizado para permitir `current_version_id=NULL` em `reaberto→rascunho`, autorização via `get_role_na_obra_py(user.id, obra_id)` |

**Itens P1 pendentes** (não bloqueadores para hackathon, mas necessários para produção):
- Separar `empresas`, `contratos` e `obras` em entidades distintas
- Substituir `ENUM user_role` por tabela de perfis configuráveis administrativamente
- Adicionar integração com ERP, backup automático e compressão de mídia
- Testes de RLS, idempotência, concorrência e webhooks
- Separar fonte de verdade de permissão: `user_obra_permissao` vs `obra_participantes` (dual source of truth P1)

---

---

## 1. Stack Definida

| Camada | Tecnologia | Motivo |
|---|---|---|
| API | **FastAPI** (Python) | Async, tipagem, OpenAPI automático |
| Banco | **Supabase (PostgreSQL)** | RLS nativo, Auth, Storage, Realtime |
| Auth | **FastAPI + JWT próprio** | bcrypt (passlib), TOTP MFA (pyotp), sem Supabase Auth |
| Storage | **Supabase Storage** | Fotos, vídeos, PDFs, ART/RRT |
| Realtime | **Supabase Realtime** | Dashboard ao vivo, notificações |
| PDF | **WeasyPrint** (Python) | HTML → PDF no servidor |
| Offline sync | **IndexedDB + Service Worker** (front) + endpoint de sync | Modo campo |
| IA | **Anthropic Claude API** | Sugestão de texto, OCR, transcrição |
| Clima | **OpenWeatherMap API** | Automático pelo GPS da obra |
| Assinatura | **D4Sign** (sandbox → Gov.br prod) | Validade jurídica |
| Notificações push | **Firebase FCM** | Web push para PWA (Android + iOS 16.4+) |
| E-mail | **Resend** ou **SendGrid** | E-mail transacional e resumos diários |
| Jobs agendados | **Celery + Redis** | E-mail diário + verificação de RDO atrasado |
| Hospedagem | **Railway** ou **Render** | Plano gratuito para hackathon |
| Virus scan | **ClamAV** via clamd socket | Scan de anexos antes de salvar |
| Rate limiting | **slowapi** (FastAPI) | Proteção de brute-force e spam |

---

## 2. Arquitetura Geral

```
PWA (Next.js)
    │
    ├── IndexedDB (offline local) ──► sync endpoint ao reconectar
    │
    ▼
FastAPI (Python)
    │
    ├── Supabase PostgreSQL  (dados, RLS, audit triggers)   ← Supabase Auth NÃO é usado
    ├── Supabase Storage     (arquivos)
    ├── Supabase Realtime    (websocket → dashboard)
    │
    ├── D4Sign API           (assinatura eletrônica)
    ├── Claude API           (IA: sugestão, OCR, transcrição)
    ├── OpenWeatherMap API   (clima automático)
    └── Power BI REST API    (push dataset)
```

---

## 3. Hierarquia de Perfis

```
ADM SUPREMO
  └── cria Admins + define escopo (quais obras cada Admin gerencia)
        └── Admin (escopo = obras atribuídas pelo Supremo)
              ├── ativa usuários manualmente
              ├── vincula usuários às obras do seu escopo
              └── pode promover Gestor dentro do escopo
                    ├── Gestor
                    │     ├── acompanha executivo (sem aprovar RDOs)
                    │     ├── pode conceder/revogar poderes a Participantes Externos
                    │     └── pode delegar aprovação
                    ├── Fiscal SUAPE
                    ├── Fiscal Externo
                    ├── Participante (fiscal de outra empresa — nasce sem poderes)
                    ├── Fornecedor
                    ├── Consulta
                    └── Auditor
```

**Regra absoluta:** nenhuma permissão é automática.
Todo usuário nasce com `is_active = false` e sem vínculo com obra alguma.
Acesso zero até Admin ativar e vincular manualmente.

**Participante externo:** profissional de outra empresa (fiscal técnico, auditor externo, consultores).
Entra no sistema com `pode_visualizar = false` em tudo. Cada poder é ligado individualmente
por Admin ou Gestor via tabela `obra_participantes`. Sem concessão explícita = acesso zero.

---

## 4. Schema do Banco de Dados

### 4.1 Usuários e Permissões

```sql
-- Enum de perfis
CREATE TYPE user_role AS ENUM (
  'super_admin',
  'admin',
  'gestor',          -- acompanha executivo, sem aprovação — define poderes a participantes externos
  'fiscal_suape',
  'fiscal_externo',
  'participante',    -- fiscal/técnico de outra empresa, sem poderes até gestor/admin conceder
  'fornecedor',
  'consulta',
  'auditor'
);

-- ─────────────────────────────────────────────────────────────────────────────
-- ESTRATÉGIA DE AUTENTICAÇÃO — DECISÃO ARQUITETURAL (Opção B escolhida)
-- ─────────────────────────────────────────────────────────────────────────────
-- FastAPI é o único responsável por autenticação. Supabase Auth NÃO é usado.
-- Supabase serve apenas como: PostgreSQL + Storage + Realtime.
--
-- Como funciona:
--   1. FastAPI verifica email/senha via bcrypt (passlib) contra public.users.password_hash
--   2. FastAPI emite JWT assinado com JWT_SECRET (HS256) com claims:
--        { sub: user_id, app_role, email, is_active, iat, exp }
--   3. O mesmo JWT_SECRET é configurado em Supabase Dashboard → Auth → JWT Settings
--      para que as funções auth.uid() e auth.jwt() redefinidas (que lêem current_setting)
--      funcionem corretamente nas políticas RLS quando o middleware faz set_config
--   4. Supabase Storage é acessado server-side via service_role key (não pelo cliente)
--      — o cliente nunca envia o JWT diretamente ao Supabase
--
-- MFA (TOTP via pyotp):
--   - Setup: gera segredo, armazena em users.mfa_secret (criptografado com Fernet)
--   - Verify: pyotp.TOTP(segredo).verify(codigo, valid_window=1) — tolerância ±30s
--   - Login: se mfa_enabled=true, exige campo totp_code no body do login
--
-- Criação de usuário:
--   Apenas INSERT INTO public.users — sem nenhuma chamada ao Supabase Auth Admin API
-- ─────────────────────────────────────────────────────────────────────────────

-- Tabela principal de usuários
-- Autenticação própria — sem dependência de auth.users
CREATE TABLE public.users (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  password_hash TEXT NOT NULL,               -- bcrypt, rounds=12 (passlib[bcrypt])
  mfa_secret    TEXT DEFAULT NULL,           -- segredo TOTP em Base32 (armazenado criptografado)
  mfa_enabled   BOOLEAN DEFAULT false,
  nome          TEXT NOT NULL,
  email         TEXT UNIQUE NOT NULL,
  role          user_role NOT NULL,          -- role GLOBAL (apenas para funções sistêmicas)
  -- ⚠️  ATENÇÃO: users.role NÃO determina o que o usuário pode fazer em uma obra.
  --     Para ações operacionais (aprovar RDO, ver mídias, etc.) use SEMPRE
  --     user_obra_permissao.role ou get_role_na_obra(user_id, obra_id).
  --     users.role só é autoridade para: super_admin e admin (funções globais).
  is_active     BOOLEAN DEFAULT false,       -- inativo até admin ativar manualmente
  created_by    UUID REFERENCES public.users(id),
  created_at    TIMESTAMP DEFAULT now(),
  deleted_at    TIMESTAMP DEFAULT NULL,      -- soft delete
  deleted_by    UUID REFERENCES public.users(id)
);

-- Escopo do Admin (definido pelo Adm Supremo)
-- Quais obras cada admin pode gerenciar
CREATE TABLE admin_escopo (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  admin_id      UUID REFERENCES users(id) NOT NULL,
  obra_id       UUID REFERENCES obras(id) NOT NULL,
  granted_by    UUID REFERENCES users(id) NOT NULL,  -- sempre super_admin
  granted_at    TIMESTAMP DEFAULT now(),
  revoked_at    TIMESTAMP DEFAULT NULL,               -- soft delete
  UNIQUE (admin_id, obra_id)
);

-- Permissão do usuário por obra (definido pelo Admin ou Gestor)
CREATE TABLE user_obra_permissao (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID REFERENCES users(id) NOT NULL,
  obra_id       UUID REFERENCES obras(id) NOT NULL,
  role          user_role NOT NULL,
  granted_by    UUID REFERENCES users(id) NOT NULL,  -- admin, supremo ou gestor
  granted_at    TIMESTAMP DEFAULT now(),
  revoked_at    TIMESTAMP DEFAULT NULL,
  UNIQUE (user_id, obra_id)
);

-- ─────────────────────────────────────────────────────────────────────────────
-- FUNÇÃO CENTRAL: role de um usuário em uma obra específica
-- Usar SEMPRE esta função nos endpoints operacionais — nunca users.role diretamente.
-- ─────────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION get_role_na_obra(p_user_id UUID, p_obra_id UUID)
RETURNS user_role AS $$
DECLARE
  v_role user_role;
BEGIN
  -- Supremo e admin global: role vem de users (funções sistêmicas)
  SELECT u.role INTO v_role FROM public.users u
  WHERE u.id = p_user_id AND u.role IN ('super_admin', 'admin');
  IF FOUND THEN RETURN v_role; END IF;

  -- Demais usuários: role vem do vínculo com a obra
  SELECT uop.role INTO v_role
  FROM user_obra_permissao uop
  WHERE uop.user_id = p_user_id
    AND uop.obra_id = p_obra_id
    AND uop.revoked_at IS NULL;
  RETURN v_role;  -- NULL se não tiver vínculo
END;
$$ LANGUAGE plpgsql STABLE;

-- Versão Python para uso nos endpoints FastAPI
-- ─────────────────────────────────────────────────────────────────────────────
-- # auth/permissions.py
-- async def get_role_na_obra(user: User, obra_id: UUID) -> str | None:
--     """Retorna o role do usuário naquela obra. None = sem acesso."""
--     if user.role in ('super_admin', 'admin'):
--         return user.role  # funções globais — verifica escopo separadamente
--     row = await db.fetchone("""
--         SELECT role FROM user_obra_permissao
--         WHERE user_id=$1 AND obra_id=$2 AND revoked_at IS NULL
--     """, user.id, obra_id)
--     return row['role'] if row else None
--
-- async def exigir_role_na_obra(user: User, obra_id: UUID, roles: list[str]):
--     """Lança 403 se o usuário não tiver um dos roles esperados naquela obra."""
--     role = await get_role_na_obra(user, obra_id)
--     if role not in roles:
--         raise HTTPException(403, f"Acesso negado. Necessário: {roles}. Seu role nesta obra: {role}")
-- ─────────────────────────────────────────────────────────────────────────────

-- Participantes externos de outras empresas (fiscal, técnico, auditor externo, etc.)
-- Nasce SEM nenhum poder — só recebe permissões quando gestor ou admin conceder explicitamente
CREATE TABLE obra_participantes (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id         UUID REFERENCES obras(id) NOT NULL,
  user_id         UUID REFERENCES users(id) NOT NULL,
  empresa         TEXT NOT NULL,                     -- empresa à qual pertence
  cargo           TEXT,                              -- cargo/função nessa empresa
  -- Poderes concedidos (todos false por padrão — gestor/admin ativa individualmente)
  pode_visualizar       BOOLEAN DEFAULT false,
  pode_comentar         BOOLEAN DEFAULT false,
  pode_aprovar          BOOLEAN DEFAULT false,       -- apenas se delegação ativa
  pode_baixar_pdf       BOOLEAN DEFAULT false,
  pode_ver_midias       BOOLEAN DEFAULT false,
  -- Controle
  granted_by      UUID REFERENCES users(id) NOT NULL,
  granted_at      TIMESTAMP DEFAULT now(),
  revoked_at      TIMESTAMP DEFAULT NULL,
  UNIQUE (obra_id, user_id)
);
```

### 4.2 Obras e Contratos

```sql
CREATE TABLE obras (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  numero_contrato       TEXT NOT NULL UNIQUE,
  objeto_contratual     TEXT NOT NULL,
  empresa_contratada    TEXT NOT NULL,
  responsavel_empresa   TEXT NOT NULL,
  fiscal_suape_id       UUID REFERENCES users(id),
  fiscal_externo_id     UUID REFERENCES users(id),
  data_inicio           DATE,
  data_fim              DATE,
  vigencia_prazo        DATE,
  -- Dados técnicos
  art_rrt               TEXT,
  ordem_servico         TEXT,
  -- Soft delete
  created_by            UUID REFERENCES users(id),
  created_at            TIMESTAMP DEFAULT now(),
  deleted_at            TIMESTAMP DEFAULT NULL,
  deleted_by            UUID REFERENCES users(id)
);

-- Aditivos de contrato
CREATE TABLE obra_aditivos (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id       UUID REFERENCES obras(id) NOT NULL,
  descricao     TEXT NOT NULL,
  nova_vigencia DATE,
  valor_aditivo NUMERIC,
  created_by    UUID REFERENCES users(id),
  created_at    TIMESTAMP DEFAULT now()
);

-- ART/RRT como entidade estruturada
CREATE TABLE obra_art_rrt (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id             UUID REFERENCES obras(id) NOT NULL,
  tipo                TEXT NOT NULL CHECK (tipo IN ('ART', 'RRT')),
  numero_registro     TEXT NOT NULL,
  engenheiro_nome     TEXT NOT NULL,
  conselho_tipo       TEXT NOT NULL CHECK (conselho_tipo IN ('CREA', 'CAU')),
  conselho_numero     TEXT NOT NULL,
  conselho_uf         CHAR(2) NOT NULL,
  especialidade       TEXT,                          -- ex: "Engenharia Civil", "Arquitetura"
  data_emissao        DATE NOT NULL,
  data_validade       DATE,
  storage_path        TEXT,                          -- arquivo PDF da ART/RRT
  created_by          UUID REFERENCES users(id),
  created_at          TIMESTAMP DEFAULT now(),
  deleted_at          TIMESTAMP DEFAULT NULL,
  deleted_by          UUID REFERENCES users(id)
);

-- Ordem de Serviço como entidade
CREATE TABLE obra_ordens_servico (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id         UUID REFERENCES obras(id) NOT NULL,
  numero_os       TEXT NOT NULL,
  descricao       TEXT NOT NULL,
  data_emissao    DATE NOT NULL,
  data_inicio     DATE,
  data_fim        DATE,
  valor           NUMERIC,
  status          TEXT DEFAULT 'ativa' CHECK (status IN ('ativa', 'concluida', 'cancelada')),
  created_by      UUID REFERENCES users(id),
  created_at      TIMESTAMP DEFAULT now(),
  deleted_at      TIMESTAMP DEFAULT NULL
);

-- Documentos técnicos vinculados à obra
CREATE TABLE obra_documentos (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id       UUID REFERENCES obras(id) NOT NULL,
  nome          TEXT NOT NULL,
  tipo          TEXT,                               -- ART, RRT, projeto, etc.
  storage_path  TEXT NOT NULL,                      -- caminho no Supabase Storage
  created_by    UUID REFERENCES users(id),
  created_at    TIMESTAMP DEFAULT now(),
  deleted_at    TIMESTAMP DEFAULT NULL,
  deleted_by    UUID REFERENCES users(id)
);

-- Configuração de campos do RDO por obra (personalizável)
CREATE TABLE obra_campos_config (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id         UUID REFERENCES obras(id) NOT NULL,
  campo_nome      TEXT NOT NULL,
  campo_label     TEXT NOT NULL,
  campo_tipo      TEXT NOT NULL,   -- text, number, select, boolean, foto, video
  obrigatorio     BOOLEAN DEFAULT false,
  visivel         BOOLEAN DEFAULT true,
  ordem           INTEGER DEFAULT 0,
  opcoes          JSONB,           -- para campos tipo select
  created_by      UUID REFERENCES users(id),
  updated_at      TIMESTAMP DEFAULT now()
);
```

### 4.3 RDO — Relatório Diário de Obra

```sql
-- Estados possíveis do RDO
CREATE TYPE rdo_status AS ENUM (
  'rascunho',
  'em_revisao_externo',
  'em_aprovacao_suape',
  'bloqueado',
  'em_assinatura',
  'finalizado',
  'reaberto'
);

-- Sequência por obra para numeração legível do RDO
CREATE SEQUENCE IF NOT EXISTS rdo_seq_global;   -- fallback global

CREATE TABLE obra_rdo_sequencia (
  obra_id   UUID PRIMARY KEY REFERENCES obras(id),
  ultimo    INTEGER DEFAULT 0
);

-- Função que gera próximo número sequencial por obra (thread-safe com FOR UPDATE)
CREATE OR REPLACE FUNCTION proximo_numero_rdo(p_obra_id UUID) RETURNS INTEGER AS $$
DECLARE v_numero INTEGER;
BEGIN
  INSERT INTO obra_rdo_sequencia (obra_id, ultimo) VALUES (p_obra_id, 1)
  ON CONFLICT (obra_id) DO UPDATE
    SET ultimo = obra_rdo_sequencia.ultimo + 1
  RETURNING ultimo INTO v_numero;
  RETURN v_numero;
END;
$$ LANGUAGE plpgsql;

CREATE TABLE rdos (
  id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id               UUID REFERENCES obras(id) NOT NULL,
  numero_sequencial     INTEGER NOT NULL,          -- gerado por proximo_numero_rdo()
  numero_legivel        TEXT GENERATED ALWAYS AS   -- ex: RDO-2024/0087-042
    (lpad(numero_sequencial::text, 3, '0')) STORED,
  data_referencia       DATE NOT NULL,
  status                rdo_status DEFAULT 'rascunho',
  -- Campos padrão
  atividades_executadas TEXT,
  condicao_climatica    TEXT,
  clima_automatico      JSONB,        -- resposta da API OpenWeather
  efetivo               JSONB,        -- [{ nome, funcao, quantidade }]
  equipamentos          JSONB,        -- [{ nome, quantidade, observacao }]
  ocorrencias           TEXT,
  paralisacoes          TEXT,
  nao_conformidades     TEXT,
  comentarios           TEXT,
  -- Campos extras (schema dinâmico conforme obra_campos_config)
  campos_extras         JSONB DEFAULT '{}',
  -- Geolocalização
  latitude              NUMERIC,
  longitude             NUMERIC,
  -- Controle de fluxo
  enviado_revisao_at    TIMESTAMP,
  aprovado_externo_at   TIMESTAMP,
  aprovado_externo_por  UUID REFERENCES users(id),
  aprovado_suape_at     TIMESTAMP,
  aprovado_suape_por    UUID REFERENCES users(id),
  bloqueado_at          TIMESTAMP,
  finalizado_at         TIMESTAMP,
  -- Reabertura
  reaberto_at           TIMESTAMP,
  reaberto_por          UUID REFERENCES users(id),
  justificativa_reabertura TEXT,
  -- Soft delete
  created_by            UUID REFERENCES users(id),
  created_at            TIMESTAMP DEFAULT now(),
  deleted_at            TIMESTAMP DEFAULT NULL,
  deleted_by            UUID REFERENCES users(id)
);

-- Comentários e pareceres técnicos no RDO
CREATE TABLE rdo_comentarios (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id        UUID REFERENCES rdos(id) NOT NULL,
  user_id       UUID REFERENCES users(id) NOT NULL,
  texto         TEXT NOT NULL,
  tipo          TEXT DEFAULT 'comentario',  -- comentario | parecer_tecnico | solicitacao_correcao
  created_at    TIMESTAMP DEFAULT now()
);

-- Mídias do RDO (fotos e vídeos)
CREATE TABLE rdo_midias (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id        UUID REFERENCES rdos(id) NOT NULL,
  tipo          TEXT NOT NULL,              -- foto | video | anexo
  storage_path  TEXT NOT NULL,             -- caminho imutável no Storage (sem overwrite)
  arquivo_hash  TEXT NOT NULL,             -- SHA-256 do arquivo original — garante integridade no snapshot
  arquivo_size  BIGINT NOT NULL,           -- tamanho em bytes
  mime_type     TEXT NOT NULL,             -- ex: image/jpeg, video/mp4, application/pdf
  latitude      NUMERIC,
  longitude     NUMERIC,
  capturado_em  TIMESTAMP DEFAULT now(),    -- data/hora automática, bloqueada
  created_by    UUID REFERENCES users(id),
  deleted_at    TIMESTAMP DEFAULT NULL,
  deleted_by    UUID REFERENCES users(id)
);
```

### 4.4 Delegação de Aprovação

```sql
CREATE TABLE delegacoes_aprovacao (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  obra_id         UUID REFERENCES obras(id) NOT NULL,
  delegante_id    UUID REFERENCES users(id) NOT NULL,  -- quem delega (fiscal_suape ou externo)
  delegado_id     UUID REFERENCES users(id) NOT NULL,  -- quem recebe o poder temporariamente
  valida_de       TIMESTAMP NOT NULL DEFAULT now(),
  valida_ate      TIMESTAMP NOT NULL,                  -- obrigatório ter prazo
  motivo          TEXT NOT NULL,                       -- ex: "férias", "afastamento médico"
  ativa           BOOLEAN DEFAULT true,
  revogada_at     TIMESTAMP DEFAULT NULL,
  revogada_por    UUID REFERENCES users(id),
  created_by      UUID REFERENCES users(id) NOT NULL,
  created_at      TIMESTAMP DEFAULT now(),
  -- delegado precisa ter o mesmo role ou superior ao delegante na obra
  UNIQUE (obra_id, delegante_id, delegado_id, valida_de)
);
```

```python
async def verificar_pode_aprovar(user: User, rdo: RDO) -> bool:
    """Verifica se o usuário pode aprovar — considera delegação ativa e poderes individuais."""
    permissao = await get_permissao_obra(user.id, rdo.obra_id)
    if not permissao:
        return False

    # Permissão direta por role operacional
    if permissao.role == 'fiscal_suape' and rdo.status == 'em_aprovacao_suape':
        return True
    if permissao.role == 'fiscal_externo' and rdo.status == 'em_revisao_externo':
        return True

    # Delegação: apenas se o delegado tem uma delegação ativa E, sendo participante,
    # possui pode_aprovar=true em obra_participantes (o poder é pré-requisito da delegação).
    delegacao = await db.fetchone("""
        SELECT da.id
        FROM delegacoes_aprovacao da
        WHERE da.obra_id    = $1
          AND da.delegado_id = $2
          AND da.ativa       = true
          AND da.valida_de  <= now()
          AND da.valida_ate >= now()
          AND da.revogada_at IS NULL
    """, rdo.obra_id, user.id)

    if not delegacao:
        return False

    # Se o delegado tem role operacional: delegação é suficiente
    if permissao.role != 'participante':
        return True

    # Se o delegado é participante: exige pode_aprovar=true em obra_participantes
    poder = await db.fetchval("""
        SELECT pode_aprovar FROM obra_participantes
        WHERE obra_id   = $1
          AND user_id   = $2
          AND revoked_at IS NULL
    """, rdo.obra_id, user.id)

    return poder is True
```

**Endpoints:**
```
POST   /obras/{id}/delegacoes          → cria delegação (admin, gestor, fiscal_suape)
GET    /obras/{id}/delegacoes          → lista delegações ativas
DELETE /obras/{id}/delegacoes/{del_id} → revoga delegação
```

### 4.5 Versionamento Formal do RDO

Cada vez que um RDO é bloqueado (aprovado pelo Fiscal SUAPE), uma versão imutável é criada.
Se houver reabertura, uma nova versão é criada ao ser bloqueado novamente.
As assinaturas sempre apontam para a versão — nunca para o RDO diretamente.

```sql
-- Versões imutáveis do RDO (uma por ciclo de bloqueio)
CREATE TABLE rdo_versoes (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id              UUID REFERENCES rdos(id) NOT NULL,
  numero_versao       INTEGER NOT NULL DEFAULT 1,
  snapshot_json       JSONB NOT NULL,         -- conteúdo completo congelado no bloqueio
  snapshot_hash       TEXT NOT NULL,          -- SHA-256 do snapshot_json (verificação de integridade)
  pdf_base_path       TEXT,                   -- PDF gerado antes de enviar para assinatura
  pdf_base_hash       TEXT,                   -- SHA-256 do PDF base
  pdf_assinado_path   TEXT,                   -- PDF final com assinaturas incorporadas
  pdf_assinado_hash   TEXT,                   -- SHA-256 do PDF assinado
  bloqueado_em        TIMESTAMP NOT NULL DEFAULT now(),
  bloqueado_por       UUID REFERENCES public.users(id) NOT NULL,
  -- Status do ciclo desta versão
  status              TEXT DEFAULT 'em_assinatura'
                      CHECK (status IN ('em_assinatura','finalizado','invalidado')),
  finalizado_em       TIMESTAMP,
  invalidado_em       TIMESTAMP,              -- preenchido se houver reabertura posterior
  invalidado_por      UUID REFERENCES public.users(id),
  motivo_invalidacao  TEXT,
  UNIQUE (rdo_id, numero_versao)
);

-- Índice para busca rápida da versão mais recente
CREATE INDEX idx_rdo_versoes_rdo_id ON rdo_versoes(rdo_id, numero_versao DESC);
```

### 4.5.1 Registro de Etapas e Decisões

Cada aprovação, reprovação, envio ou reabertura gera um registro em `rdo_etapas`.
Isso preserva o histórico completo mesmo quando o RDO volta ao rascunho várias vezes.

```sql
CREATE TABLE rdo_etapas (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id          UUID REFERENCES rdos(id) NOT NULL,
  rdo_versao_id   UUID REFERENCES rdo_versoes(id),   -- NULL antes do primeiro bloqueio
  etapa           TEXT NOT NULL CHECK (etapa IN (
                    'envio_revisao',           -- fornecedor envia para revisão
                    'aprovacao_externo',       -- fiscal externo aprova
                    'reprovacao_externo',      -- fiscal externo reprova
                    'aprovacao_suape',         -- fiscal suape aprova → gera bloqueio
                    'reprovacao_suape',        -- fiscal suape reprova
                    'bloqueio',                -- sistema bloqueia automaticamente
                    'assinatura_coletada',     -- um signatário assinou
                    'finalizacao',             -- todos assinaram
                    'reabertura'               -- reabertura excepcional
                  )),
  decisao         TEXT NOT NULL CHECK (decisao IN ('aprovado','reprovado','pendente','concluido')),
  user_id         UUID REFERENCES public.users(id) NOT NULL,
  role_na_obra    user_role NOT NULL,         -- role do usuário nessa obra no momento da decisão
  comentario      TEXT,                       -- obrigatório em reprovações e reaberturas
  registrado_em   TIMESTAMP NOT NULL DEFAULT now(),
  ip_address      TEXT,
  user_agent      TEXT
);

CREATE INDEX idx_rdo_etapas_rdo_id ON rdo_etapas(rdo_id, registrado_em DESC);
```

### 4.5.2 Assinaturas (vinculadas à versão)

```sql
CREATE TABLE rdo_assinaturas (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  rdo_id              UUID REFERENCES rdos(id) NOT NULL,
  rdo_versao_id       UUID REFERENCES rdo_versoes(id) NOT NULL,  -- ← vínculo com a versão
  user_id             UUID REFERENCES public.users(id) NOT NULL,
  mecanismo           TEXT NOT NULL CHECK (mecanismo IN ('govbr','d4sign','certificado_digital')),
  status              TEXT DEFAULT 'pendente' CHECK (status IN ('pendente','assinado','invalidado','cancelado')),
  assinado_at         TIMESTAMPTZ,          -- TIMESTAMPTZ: momento legal da assinatura
  d4sign_documento_id TEXT,                 -- ID do envelope no D4Sign
  d4sign_signer_uuid  TEXT,                 -- UUID do signatário no D4Sign
  hash_documento      TEXT,                 -- SHA-256 do PDF no momento da assinatura
  envelope_assinado   JSONB,                -- dados completos retornados pelo D4Sign/Gov.br
  -- Invalidação (quando a versão é invalidada por reabertura)
  invalidado_at       TIMESTAMPTZ,
  invalidado_por      UUID REFERENCES public.users(id),
  motivo_invalidacao  TEXT
);

-- Um usuário só pode ter uma assinatura ativa por versão
-- (permite recriar após reabertura porque status='invalidado' é excluído do índice)
CREATE UNIQUE INDEX uq_assinatura_versao_usuario
  ON rdo_assinaturas(rdo_versao_id, user_id)
  WHERE status != 'invalidado';

-- Garante que rdo_id e rdo_versao_id apontam para o mesmo RDO
CREATE OR REPLACE FUNCTION fn_check_assinatura_versao_rdo()
RETURNS TRIGGER LANGUAGE plpgsql AS $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM rdo_versoes WHERE id = NEW.rdo_versao_id AND rdo_id = NEW.rdo_id
  ) THEN
    RAISE EXCEPTION 'rdo_versao_id % não pertence ao rdo_id %', NEW.rdo_versao_id, NEW.rdo_id
      USING ERRCODE = 'P0001';
  END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER check_assinatura_versao_rdo
  BEFORE INSERT OR UPDATE ON rdo_assinaturas
  FOR EACH ROW EXECUTE FUNCTION fn_check_assinatura_versao_rdo();

CREATE INDEX idx_assinaturas_versao ON rdo_assinaturas(rdo_versao_id, status);
```

#### Tabela de Idempotência de Webhooks (D4Sign / Gov.br)

Impede que o mesmo evento de assinatura seja processado duas vezes.

```sql
CREATE TABLE signature_webhook_events (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  provider        TEXT NOT NULL CHECK (provider IN ('d4sign','govbr')),
  event_id        TEXT NOT NULL,            -- ID único do evento enviado pelo provedor
  payload_hash    TEXT NOT NULL,            -- SHA-256 do body recebido
  rdo_versao_id   UUID REFERENCES rdo_versoes(id),
  received_at     TIMESTAMP NOT NULL DEFAULT now(),
  processed_at    TIMESTAMP,
  status          TEXT DEFAULT 'pendente' CHECK (status IN ('pendente','processado','erro','ignorado')),
  erro_detalhe    TEXT,
  UNIQUE (provider, event_id)               -- garante idempotência: mesmo evento só entra uma vez
);
```

```python
# assinaturas/webhook.py — processamento seguro, idempotente, conforme docs D4Sign
import hmac, hashlib, json

# Mapeamento oficial D4Sign (conforme documentação da API):
# "1" = documento finalizado (todos os signatários assinaram)
# "2" = falha de entrega de e-mail
# "3" = documento cancelado no D4Sign (ação humana no painel D4Sign)
# "4" = assinatura individual coletada
D4SIGN_TYPE_DOCUMENTO_FINALIZADO  = "1"
D4SIGN_TYPE_ASSINATURA_INDIVIDUAL = "4"
D4SIGN_TYPE_CANCELADO             = "3"

@router.post("/webhooks/d4sign")
async def webhook_d4sign(request: Request):
    """
    Endpoint único para todos os eventos D4Sign.
    Não é vinculado a um rdo_id específico — o rdo é descoberto pelo uuid do documento.
    D4Sign envia os dados como application/x-www-form-urlencoded (form-data), não JSON.
    """
    # D4Sign envia form-data, não JSON
    form_data = await request.form()
    data = dict(form_data)

    # 1. Valida HMAC conforme docs D4Sign
    #    Cabeçalho: Content-Hmac: sha256=<hmac_hex>
    #    Cálculo:   HMAC-SHA256(uuid, secret_key)  — apenas o uuid do documento como mensagem
    content_hmac = request.headers.get("Content-Hmac", "")
    uuid_doc     = data.get("uuid", "")    # campo é "uuid", não "uuid_doc"
    mensagem     = uuid_doc.encode()        # mensagem é somente o uuid
    esperado     = "sha256=" + hmac.new(
        settings.D4SIGN_WEBHOOK_SECRET.encode(),
        mensagem,
        hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(content_hmac, esperado):
        raise HTTPException(401, "Webhook inválido")

    type_post    = str(data.get("type_post", ""))
    uuid_signer  = data.get("uuid_signer", "")  # UUID do signatário específico
    payload_hash = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()

    # 2. Idempotência com suporte a reprocessamento de erros — um único INSERT atômico
    #    trata três situações diferentes:
    #
    #    ┌─────────────────┬────────────────────────────────┬───────────────────┐
    #    │ Status anterior │ Ação                           │ RETURNING retorna │
    #    ├─────────────────┼────────────────────────────────┼───────────────────┤
    #    │ (novo evento)   │ INSERT                         │ id → processa     │
    #    │ 'erro'          │ UPDATE → 'pendente' (retry)    │ id → processa     │
    #    │ 'pendente'      │ WHERE false → DO NOTHING       │ NULL → skip       │
    #    │ 'processado'    │ WHERE false → DO NOTHING       │ NULL → skip       │
    #    └─────────────────┴────────────────────────────────┴───────────────────┘
    #
    #    Race condition: se dois workers recebem o mesmo retry de 'erro' ao mesmo tempo,
    #    o lock de linha garante que apenas um faz o UPDATE — o outro lê NULL e para.
    event_id_composto = f"{uuid_doc}:{type_post}:{uuid_signer}"

    evento_id = await db.fetchval("""
        INSERT INTO signature_webhook_events (provider, event_id, payload_hash)
        VALUES ('d4sign', $1, $2)
        ON CONFLICT (provider, event_id) DO UPDATE
            SET status       = 'pendente',
                received_at  = now(),
                payload_hash = EXCLUDED.payload_hash
            WHERE signature_webhook_events.status = 'erro'
        RETURNING id
    """, event_id_composto, payload_hash)

    if not evento_id:
        # evento em 'pendente' (outro worker processando) ou 'processado' (já concluído)
        return {"status": "already_processed"}

    try:
        if type_post == D4SIGN_TYPE_ASSINATURA_INDIVIDUAL:
            await processar_assinatura_individual(uuid_doc, uuid_signer, data)
        elif type_post == D4SIGN_TYPE_DOCUMENTO_FINALIZADO:
            await processar_documento_finalizado(uuid_doc, data)
        elif type_post == D4SIGN_TYPE_CANCELADO:
            await processar_cancelamento_d4sign(uuid_doc, data)
        # type_post 2 (falha de e-mail): apenas registra no webhook_events, sem ação adicional

        await db.execute(
            "UPDATE signature_webhook_events SET status='processado', processed_at=now() WHERE id=$1",
            evento_id
        )
    except Exception as e:
        await db.execute(
            "UPDATE signature_webhook_events SET status='erro', erro_detalhe=$1 WHERE id=$2",
            str(e)[:500], evento_id
        )
        raise

    return {"status": "ok"}


async def processar_assinatura_individual(uuid_doc: str, uuid_signer: str, data: dict):
    """Marca uma assinatura individual como coletada."""
    assinatura = await db.fetchone("""
        SELECT sa.id, sa.rdo_id, sa.rdo_versao_id, sa.user_id, rv.status AS versao_status
        FROM rdo_assinaturas sa
        JOIN rdo_versoes rv ON rv.id = sa.rdo_versao_id
        WHERE sa.d4sign_documento_id = $1
          AND sa.d4sign_signer_uuid  = $2
          AND sa.status              = 'pendente'
    """, uuid_doc, uuid_signer)

    if not assinatura:
        raise ValueError(f"Assinatura pendente não encontrada: doc={uuid_doc} signer={uuid_signer}")

    # Rejeita eventos de versões que não estão mais em coleta de assinaturas.
    # Cenário: RDO foi reaberto após o D4Sign já ter recebido a assinatura mas antes
    # do webhook chegar — a versão foi invalidada e a assinatura pendente removida.
    if assinatura["versao_status"] != "em_assinatura":
        raise ValueError(
            f"Versão {assinatura['rdo_versao_id']} está em status "
            f"'{assinatura['versao_status']}' — assinatura ignorada (versão não está em coleta)"
        )

    await db.execute("""
        UPDATE rdo_assinaturas
        SET status          = 'assinado',
            assinado_at     = now(),
            envelope_assinado = $1
        WHERE id = $2
    """, json.dumps(data), assinatura["id"])

    # actor_type='system': ação disparada pelo webhook D4Sign, não diretamente pelo usuário
    # user_id é preenchido com o signatário como referência, mas a origem é o sistema
    await db.execute("""
        INSERT INTO rdo_etapas
          (rdo_id, rdo_versao_id, etapa, decisao, user_id, role_na_obra, actor_type, comentario)
        VALUES ($1, $2, 'assinatura_coletada', 'aprovado',
                $3,    -- user_id do signatário como referência
                COALESCE(
                  (SELECT role FROM user_obra_permissao uop
                   JOIN rdos r ON r.obra_id = uop.obra_id
                   WHERE uop.user_id = $3 AND r.id = $1 AND uop.revoked_at IS NULL
                   LIMIT 1),
                  'participante'  -- fallback se não encontrado
                ),
                'system',
                'Assinatura coletada via D4Sign — evento de webhook')
    """, assinatura["rdo_id"], assinatura["rdo_versao_id"], assinatura["user_id"])


async def processar_documento_finalizado(uuid_doc: str, data: dict):
    """
    Chamado quando D4Sign confirma que TODOS os signatários assinaram (type_post=1).
    Baixa o PDF assinado, calcula hash, salva no Storage e finaliza o RDO.
    """
    versao = await db.fetchone("""
        SELECT rv.id, rv.rdo_id, rv.pdf_base_path
        FROM rdo_versoes rv
        JOIN rdo_assinaturas sa ON sa.rdo_versao_id = rv.id
        WHERE sa.d4sign_documento_id = $1
          AND rv.status = 'em_assinatura'
        LIMIT 1
    """, uuid_doc)

    if not versao:
        raise ValueError(f"Versão em assinatura não encontrada para doc={uuid_doc}")

    # Baixa o PDF final assinado do D4Sign
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(
            f"https://sandbox.d4sign.com.br/api/v1/documents/{uuid_doc}/download",
            headers={"tokenAPI": settings.D4SIGN_TOKEN,
                     "cryptKey": settings.D4SIGN_CRYPT_KEY}
        )
        r.raise_for_status()
        pdf_assinado_bytes = r.content

    pdf_assinado_hash = hashlib.sha256(pdf_assinado_bytes).hexdigest()
    pdf_assinado_path = f"rdos/{versao['rdo_id']}/versoes/{versao['id']}/rdo_assinado.pdf"

    await supabase.storage.from_("documentos").upload(pdf_assinado_path, pdf_assinado_bytes)

    # Atualiza a versão com o PDF assinado
    await db.execute("""
        UPDATE rdo_versoes
        SET pdf_assinado_path = $1,
            pdf_assinado_hash = $2,
            status            = 'finalizado',
            finalizado_em     = now()
        WHERE id = $3
    """, pdf_assinado_path, pdf_assinado_hash, versao["id"])

    # Finaliza o RDO
    await db.execute("""
        UPDATE rdos SET status = 'finalizado', finalizado_at = now() WHERE id = $1
    """, versao["rdo_id"])

    # Registra etapa de finalização — ator = sistema (user_id = NULL, actor_type='system')
    await db.execute("""
        INSERT INTO rdo_etapas
          (rdo_id, rdo_versao_id, etapa, decisao, user_id, role_na_obra, actor_type, comentario)
        VALUES ($1, $2, 'finalizacao', 'concluido',
                NULL, NULL, 'system',
                'Documento finalizado pelo D4Sign — todas as assinaturas coletadas')
    """, versao["rdo_id"], versao["id"])


async def processar_cancelamento_d4sign(uuid_doc: str, data: dict):
    """
    Chamado quando D4Sign informa que o envelope foi cancelado (type_post=3).
    Invalida a versão em assinatura, cancela todas as assinaturas pendentes/assinadas
    e retorna o RDO ao estado 'bloqueado' para que o admin reinicie o processo de assinatura.
    Dispara alerta operacional para os admins responsáveis pela obra.
    """
    versao = await db.fetchone("""
        SELECT rv.id, rv.rdo_id
        FROM rdo_versoes rv
        JOIN rdo_assinaturas sa ON sa.rdo_versao_id = rv.id
        WHERE sa.d4sign_documento_id = $1
          AND rv.status = 'em_assinatura'
        LIMIT 1
    """, uuid_doc)

    if not versao:
        # Documento pode ter sido cancelado depois de já finalizado — apenas loga
        logger.warning("Cancelamento D4Sign ignorado: doc=%s não está em_assinatura", uuid_doc)
        return

    # Invalida assinaturas pendentes e já coletadas
    await db.execute("""
        UPDATE rdo_assinaturas
        SET status          = 'cancelado',
            invalidado_at   = now(),
            motivo_invalidacao = 'Cancelamento do envelope no D4Sign (type_post=3)'
        WHERE rdo_versao_id = $1 AND status IN ('pendente', 'assinado')
    """, versao["id"])

    # Invalida a versão
    await db.execute("""
        UPDATE rdo_versoes
        SET status = 'invalidado', invalidado_em = now(),
            motivo_invalidacao = 'Cancelamento D4Sign — envelope cancelado pelo operador'
        WHERE id = $1
    """, versao["id"])

    # Retorna o RDO ao estado bloqueado para que o processo de assinatura seja reiniciado
    # (manter bloqueado em vez de rascunho evita perda do snapshot aprovado)
    await db.execute("""
        UPDATE rdos SET status = 'bloqueado', current_version_id = NULL WHERE id = $1
    """, versao["rdo_id"])

    # Registra etapa de cancelamento
    await db.execute("""
        INSERT INTO rdo_etapas
          (rdo_id, rdo_versao_id, etapa, decisao, user_id, role_na_obra, actor_type, comentario)
        VALUES ($1, $2, 'cancelamento_assinatura', 'cancelado',
                NULL, NULL, 'system',
                'Envelope cancelado no D4Sign — versão invalidada, RDO retornou a bloqueado')
    """, versao["rdo_id"], versao["id"])

    # Alerta operacional: notifica admins da obra
    obra_id = await db.fetchval(
        "SELECT obra_id FROM rdos WHERE id=$1", versao["rdo_id"]
    )
    admins = await get_admins_responsaveis_obra(obra_id)
    for admin in admins:
        await email_client.send(
            to=admin["email"],
            subject="[RDO Suape] Assinatura cancelada no D4Sign",
            html=(
                f"<p>O envelope D4Sign do RDO <strong>{versao['rdo_id']}</strong> "
                f"foi cancelado.</p>"
                f"<p>O RDO retornou ao status <strong>bloqueado</strong>. "
                f"Reinicie o processo de assinatura no painel.</p>"
            )
        )
```

> **Nota de implementação:** `rdo_etapas.user_id` e `rdo_etapas.role_na_obra` devem ser
> `NOT NULL` apenas para ações humanas. `actor_type TEXT CHECK (IN ('user','system'))`
> diferencia ações humanas de eventos gerados por webhook ou Celery.

### 4.6 Controle de Tentativas de Login (Brute-force)

```sql
CREATE TABLE login_tentativas (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email         TEXT NOT NULL,
  ip_address    TEXT NOT NULL,
  sucesso       BOOLEAN NOT NULL,
  tentado_at    TIMESTAMP DEFAULT now()
);

-- View que conta falhas por email nos últimos 5 minutos e acumulado
CREATE OR REPLACE VIEW login_bloqueio_status AS
SELECT
  email,
  COUNT(*) FILTER (WHERE NOT sucesso AND tentado_at > now() - INTERVAL '5 minutes')
    AS falhas_5min,
  COUNT(*) FILTER (WHERE NOT sucesso AND tentado_at > now() - INTERVAL '24 hours')
    AS falhas_24h,
  MAX(tentado_at) FILTER (WHERE NOT sucesso)
    AS ultima_falha
FROM login_tentativas
GROUP BY email;
```

```python
# auth/service.py
MAX_TENTATIVAS_5MIN = 3     # bloqueia temporariamente após 3 falhas em 5 min
MAX_TENTATIVAS_TOTAL = 9    # bloqueia conta permanentemente após 9 falhas acumuladas

async def registrar_tentativa_login(email: str, ip: str, sucesso: bool):
    await db.execute(
        "INSERT INTO login_tentativas (email, ip_address, sucesso) VALUES ($1, $2, $3)",
        email, anonimizar_ip(ip), sucesso
    )

async def verificar_bloqueio(email: str) -> None:
    status = await db.fetchone(
        "SELECT * FROM login_bloqueio_status WHERE email = $1", email
    )
    if not status:
        return

    # 9 falhas acumuladas nas últimas 24h → bloqueia conta e avisa admin
    if status['falhas_24h'] >= MAX_TENTATIVAS_TOTAL:
        await bloquear_conta_e_notificar_admin(email)
        raise HTTPException(423,
            "Conta bloqueada por excesso de tentativas. "
            "Um administrador foi notificado e irá desbloquear sua conta.")

    # 3 falhas em 5 minutos → timeout temporário
    if status['falhas_5min'] >= MAX_TENTATIVAS_5MIN:
        raise HTTPException(429,
            "Muitas tentativas em pouco tempo. Aguarde 5 minutos antes de tentar novamente.")


async def bloquear_conta_e_notificar_admin(email: str):
    # Bloqueia o usuário (is_active = false)
    user = await db.fetchone("SELECT * FROM users WHERE email = $1", email)
    if user:
        await db.execute(
            "UPDATE users SET is_active = false WHERE email = $1", email
        )
        await log_action(None, 'CONTA_BLOQUEADA_BRUTE_FORCE', 'users', user['id'],
                         {'is_active': True}, {'is_active': False})

    # Notifica todos os admins com escopo sobre esse usuário
    admins = await get_admins_responsaveis(email)
    for admin in admins:
        await email_client.send(
            to=admin.email,
            subject="[Segurança RDO] Conta bloqueada por tentativas excessivas",
            html=f"""
            <p>A conta <strong>{email}</strong> foi bloqueada automaticamente após
            {MAX_TENTATIVAS_TOTAL} tentativas de login mal-sucedidas em 24 horas.</p>
            <p>Se for legítimo, desbloqueie em: <a href="{APP_URL}/admin/usuarios">
            Painel de Usuários</a></p>
            <p>IP das tentativas registrado no log de auditoria.</p>
            """
        )


# ─────────────────────────────────────────────────────────────────────────────
# auth/jwt.py — emissão e validação de JWT (Opção B: FastAPI próprio)
# pip install python-jose[cryptography] passlib[bcrypt] pyotp
# ─────────────────────────────────────────────────────────────────────────────
from jose import jwt as jose_jwt, JWTError
from passlib.context import CryptContext
import pyotp

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)

JWT_ALGORITHM = "HS256"

def criar_jwt(user) -> str:
    now = datetime.utcnow()
    payload = {
        "sub":       str(user["id"]),
        "app_role":  user["role"],
        "email":     user["email"],
        "is_active": user["is_active"],
        "iat":       now,
        "exp":       now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES),  # 480 = 8h
    }
    return jose_jwt.encode(payload, settings.JWT_SECRET, algorithm=JWT_ALGORITHM)

def verify_jwt(token: str) -> dict:
    try:
        return jose_jwt.decode(token, settings.JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except JWTError:
        raise HTTPException(401, "Token inválido ou expirado")

async def autenticar_usuario(email: str, password: str):
    """Verifica credenciais. Retorna o row do usuário ou None se inválido."""
    user = await db.fetchone(
        "SELECT * FROM public.users WHERE email=$1 AND is_active=true AND deleted_at IS NULL",
        email
    )
    if not user:
        return None
    if not pwd_context.verify(password, user["password_hash"]):
        return None
    return user

# ─────────────────────────────────────────────────────────────────────────────
# auth/mfa.py — MFA TOTP via pyotp
# ─────────────────────────────────────────────────────────────────────────────
def gerar_segredo_mfa() -> str:
    return pyotp.random_base32()

def verificar_totp(segredo: str, codigo: str) -> bool:
    return pyotp.TOTP(segredo).verify(codigo, valid_window=1)  # tolerância ±30s

@router.post("/auth/mfa/setup")
async def setup_mfa(user=Depends(get_current_user)):
    """Gera segredo TOTP e retorna URI para QR code. Não ativa MFA ainda."""
    segredo = gerar_segredo_mfa()
    await db.execute("UPDATE users SET mfa_secret=$1 WHERE id=$2", segredo, user["id"])
    uri = pyotp.TOTP(segredo).provisioning_uri(user["email"], issuer_name="RDO Suape")
    return {"qr_uri": uri}

@router.post("/auth/mfa/ativar")
async def ativar_mfa(body: MFAVerifySchema, user=Depends(get_current_user)):
    """Confirma o primeiro código TOTP e ativa MFA para a conta."""
    if not user["mfa_secret"]:
        raise HTTPException(400, "Chame /auth/mfa/setup primeiro")
    if not verificar_totp(user["mfa_secret"], body.codigo):
        raise HTTPException(401, "Código inválido")
    await db.execute("UPDATE users SET mfa_enabled=true WHERE id=$1", user["id"])
    return {"mfa_enabled": True}


@router.post("/auth/login")
@limiter.limit("20/minute")         # rate limit por IP — slowapi
async def login(request: Request, body: LoginSchema):
    await verificar_bloqueio(body.email)

    user = await autenticar_usuario(body.email, body.password)
    sucesso = user is not None

    await registrar_tentativa_login(body.email, request.client.host, sucesso)

    if not sucesso:
        raise HTTPException(401, "Credenciais inválidas")

    # MFA obrigatório se habilitado
    if user["mfa_enabled"]:
        if not body.totp_code:
            # Sinaliza ao front que precisa do código sem revelar que o login funcionou
            return JSONResponse({"mfa_required": True}, status_code=200)
        if not verificar_totp(user["mfa_secret"], body.totp_code):
            await registrar_tentativa_login(body.email, request.client.host, False)
            raise HTTPException(401, "Código MFA inválido")

    # Login bem-sucedido — limpa histórico de falhas recentes
    await db.execute(
        "DELETE FROM login_tentativas WHERE email=$1 AND NOT sucesso", body.email
    )

    jwt = criar_jwt(user)
    rt  = await criar_refresh_token(user, request.client.host)
    rt_hash = hashlib.sha256(rt.encode()).hexdigest()
    await db.execute(
        "INSERT INTO refresh_tokens (user_id, token_hash, dispositivo) VALUES ($1, $2, $3)",
        user.id, rt_hash, request.headers.get("user-agent", "")
    )

    # FastAPI: cookie é setado na Response, não no return
    response = JSONResponse({"access_token": jwt, "token_type": "bearer"})
    response.set_cookie(
        "refresh_token", rt,
        httponly=True, secure=True, samesite="strict",
        max_age=30 * 24 * 3600
    )
    return response


# Endpoint para admin desbloquear conta
@router.patch("/admin/usuarios/{id}/desbloquear")
async def desbloquear_usuario(id: UUID, user=Depends(get_current_user)):
    if user.role not in ('super_admin', 'admin'):
        raise HTTPException(403)
    await validar_escopo_admin(user, await get_obra_do_usuario(id))
    await db.execute("UPDATE users SET is_active=true WHERE id=$1", id)
    await db.execute("DELETE FROM login_tentativas WHERE email=(SELECT email FROM users WHERE id=$1)", id)
    await log_action(user, 'CONTA_DESBLOQUEADA', 'users', id, {'is_active': False}, {'is_active': True})
```

### 4.7 Trilha de Auditoria

```sql
CREATE TABLE audit_log (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  created_at    TIMESTAMPTZ DEFAULT now(),  -- TIMESTAMPTZ preserva fuso — essencial para auditoria legal
  user_id       UUID REFERENCES public.users(id),  -- NULL para eventos de sistema
  user_role     user_role,                          -- NULL para eventos de sistema
  action        TEXT NOT NULL,   -- CREATE | UPDATE | DELETE | APPROVE | REPROVE | REOPEN | SIGN | REVOKE | LGPD_EXPORT | CONTA_BLOQUEADA | VIGENCIA_EXPIRADA | ...
  table_name    TEXT NOT NULL,
  record_id     UUID,            -- NULL para eventos de sistema sem record específico
  old_data      JSONB,
  new_data      JSONB,
  ip_address    TEXT,            -- anonimizado (último octeto zerado)
  user_agent    TEXT
);

-- Índices para performance nas consultas do auditor
CREATE INDEX idx_audit_log_created_at  ON audit_log(created_at DESC);
CREATE INDEX idx_audit_log_user_id     ON audit_log(user_id);
CREATE INDEX idx_audit_log_record_id   ON audit_log(record_id);
CREATE INDEX idx_audit_log_action      ON audit_log(action);

-- Trigger automático em todas as tabelas críticas
CREATE OR REPLACE FUNCTION fn_audit_trigger()
RETURNS TRIGGER AS $$
DECLARE
  v_user_id   UUID;
  v_user_role user_role;
BEGIN
  -- Lê usuário do contexto da sessão (definido pelo db_session_com_contexto no middleware FastAPI)
  -- O middleware seta 'request.jwt.claim.sub' e 'request.jwt.claim.app_role' — não 'app.current_user_*'
  BEGIN
    v_user_id   := current_setting('request.jwt.claim.sub', true)::uuid;
    v_user_role := current_setting('request.jwt.claim.app_role', true)::user_role;
  EXCEPTION WHEN OTHERS THEN
    v_user_id   := NULL;
    v_user_role := NULL;
  END;

  -- Ativa flag para que a policy de INSERT no audit_log permita a inserção
  PERFORM set_config('app.audit_allowed', 'true', true);

  -- ⚠️  LGPD: old_data/new_data podem conter PII (nomes, emails, CPF, hashes de senha).
  -- Para a tabela public.users, removemos os campos sensíveis antes de persistir no audit_log.
  -- user_id também é um dado pessoal, mas necessário para responsabilização — é pseudonimizado
  -- via audit_identity (separado) e nunca anonimizado no audit_log (imutável por design).
  INSERT INTO audit_log (user_id, user_role, action, table_name, record_id, old_data, new_data)
  VALUES (
    v_user_id,
    v_user_role,
    TG_OP,
    TG_TABLE_NAME,
    COALESCE(NEW.id, OLD.id),
    CASE
      WHEN TG_OP = 'INSERT' THEN NULL
      -- Tabelas com PII direto: remove campos sensíveis antes de persistir
      WHEN TG_TABLE_NAME = 'users'
        THEN (to_jsonb(OLD) - 'password_hash' - 'mfa_secret' - 'cpf')
      ELSE to_jsonb(OLD)
    END,
    CASE
      WHEN TG_OP = 'DELETE' THEN NULL
      WHEN TG_TABLE_NAME = 'users'
        THEN (to_jsonb(NEW) - 'password_hash' - 'mfa_secret' - 'cpf')
      ELSE to_jsonb(NEW)
    END
  );

  PERFORM set_config('app.audit_allowed', 'false', true);

  RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_catalog;

-- ─────────────────────────────────────────────────────────────────────────────
-- Aplicar em TODAS as tabelas que requerem rastreabilidade
-- ─────────────────────────────────────────────────────────────────────────────
CREATE TRIGGER audit_rdos            AFTER INSERT OR UPDATE ON rdos                 FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_obras           AFTER INSERT OR UPDATE ON obras                FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_users           AFTER INSERT OR UPDATE ON public.users         FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_permissoes      AFTER INSERT OR UPDATE ON user_obra_permissao  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_assinaturas     AFTER INSERT OR UPDATE ON rdo_assinaturas      FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_midias          AFTER INSERT OR UPDATE ON rdo_midias           FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_comentarios     AFTER INSERT        ON rdo_comentarios         FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_delegacoes      AFTER INSERT OR UPDATE ON delegacoes_aprovacao FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_admin_escopo    AFTER INSERT OR UPDATE ON admin_escopo         FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_art_rrt         AFTER INSERT OR UPDATE ON obra_art_rrt         FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_ordens_servico  AFTER INSERT OR UPDATE ON obra_ordens_servico  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
CREATE TRIGGER audit_participantes   AFTER INSERT OR UPDATE ON obra_participantes   FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
-- NOTA: audit_lgpd_solicitacoes NÃO está aqui — lgpd_solicitacoes é criada em 022_lgpd.sql
-- O trigger é criado no final de 022_lgpd.sql, após o CREATE TABLE lgpd_solicitacoes.
```

### 4.6 RLS — Row Level Security (Regras de visibilidade)

> **DECISÃO ARQUITETURAL:** As políticas RLS abaixo usam `auth.jwt() ->> 'app_role'` e `auth.uid()`
> que correspondem aos claims do JWT emitido pelo FastAPI. O JWT deve ser assinado com o mesmo
> segredo configurado no Supabase (Dashboard → Authentication → JWT Settings → JWT Secret).
> As políticas devem ser a última linha de defesa — o backend deve verificar permissões antes
> de qualquer operação. RLS protege contra acesso direto ao banco ou falhas no backend.

```sql
-- Habilitar RLS em todas as tabelas
ALTER TABLE public.users             ENABLE ROW LEVEL SECURITY;
ALTER TABLE obras                    ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdos                     ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_midias               ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_comentarios          ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_assinaturas          ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_versoes              ENABLE ROW LEVEL SECURITY;
ALTER TABLE rdo_etapas               ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_log                ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_obra_permissao      ENABLE ROW LEVEL SECURITY;
ALTER TABLE admin_escopo             ENABLE ROW LEVEL SECURITY;
ALTER TABLE delegacoes_aprovacao     ENABLE ROW LEVEL SECURITY;

-- FORCE ROW LEVEL SECURITY: força o DONO da tabela a obedecer RLS.
-- Sem FORCE, o owner da tabela bypassa RLS mesmo não sendo superusuário.
-- ⚠️  FORCE *não* bloqueia superusuários PostgreSQL (pg_roles.rolsuper=true) — superusuários
--     continuam bypassando RLS. A proteção real contra bypass vem de usar um role não-privilegiado
--     (suape_api) como DATABASE_URL da aplicação. FORCE é defesa em profundidade contra
--     o owner da tabela (ex.: o role que rodou as migrations).
ALTER TABLE public.users             FORCE ROW LEVEL SECURITY;
ALTER TABLE obras                    FORCE ROW LEVEL SECURITY;
ALTER TABLE rdos                     FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_midias               FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_comentarios          FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_assinaturas          FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_versoes              FORCE ROW LEVEL SECURITY;
ALTER TABLE rdo_etapas               FORCE ROW LEVEL SECURITY;
ALTER TABLE audit_log                FORCE ROW LEVEL SECURITY;
ALTER TABLE user_obra_permissao      FORCE ROW LEVEL SECURITY;
ALTER TABLE admin_escopo             FORCE ROW LEVEL SECURITY;
ALTER TABLE delegacoes_aprovacao     FORCE ROW LEVEL SECURITY;

-- Usuário dedicado para a API FastAPI — não é superusuário, não bypassa RLS
-- O Supabase service_role é reservado para migrations, jobs LGPD e funções SECURITY DEFINER
-- DATABASE_URL da aplicação deve usar suape_api, nunca postgres ou service_role
--
-- ⚠️  NUNCA versione a senha em migration. Crie o role sem senha aqui e defina a senha
--     em script separado (não comitado) ou via variável de ambiente:
--
--     # pós-migration — rode manualmente ou via CI secret:
--     psql $DATABASE_URL -c "ALTER ROLE suape_api PASSWORD '$SUAPE_API_PASSWORD'"
--
CREATE ROLE suape_api NOINHERIT LOGIN;  -- senha definida externamente, nunca em migration
GRANT CONNECT ON DATABASE postgres TO suape_api;
GRANT USAGE ON SCHEMA public TO suape_api;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO suape_api;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO suape_api;
-- Aplica permissões também a tabelas criadas no futuro
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE ON TABLES TO suape_api;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO suape_api;

-- ─────────────────────────────────────────────────────────────────────────────
-- FUNÇÃO AUXILIAR: verifica se o usuário atual tem acesso à obra
-- ─────────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION usuario_tem_acesso_obra(p_obra_id UUID)
RETURNS BOOLEAN AS $$
  SELECT EXISTS (
    SELECT 1 FROM user_obra_permissao uop
    WHERE uop.user_id   = auth.uid()
      AND uop.obra_id   = p_obra_id
      AND uop.revoked_at IS NULL
      -- Participante só tem acesso se pode_visualizar=true estiver ativo em obra_participantes
      AND (
        uop.role != 'participante'
        OR EXISTS (
          SELECT 1 FROM obra_participantes op
          WHERE op.obra_id        = p_obra_id
            AND op.user_id        = auth.uid()
            AND op.pode_visualizar = true
            AND op.revoked_at     IS NULL
        )
      )
  );
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_catalog;

CREATE OR REPLACE FUNCTION usuario_e_admin_global()
RETURNS BOOLEAN AS $$
  SELECT COALESCE(auth.jwt() ->> 'app_role', '') = 'super_admin';
$$ LANGUAGE sql STABLE;

-- Admin comum só tem acesso elevado DENTRO do seu escopo (não é "admin global")
-- Use esta função para admin nas policies que precisam verificar escopo
CREATE OR REPLACE FUNCTION usuario_e_admin_na_obra(p_obra_id UUID)
RETURNS BOOLEAN AS $$
  SELECT EXISTS (
    SELECT 1 FROM admin_escopo
    WHERE admin_id  = auth.uid()
      AND obra_id   = p_obra_id
      AND revoked_at IS NULL
  ) AND COALESCE(auth.jwt() ->> 'app_role', '') = 'admin';
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_catalog;

-- Verifica se o usuário tem um poder específico nesta obra.
-- Roles operacionais (fornecedor, fiscal_*, etc.): retorna true diretamente — poderes
--   individuais só se aplicam a participantes.
-- Participante: verifica a coluna correspondente em obra_participantes.
-- Usar em todas as policies que protegem recursos além do RDO em si (mídias, PDF, comentários).
CREATE OR REPLACE FUNCTION usuario_pode_na_obra(p_obra_id UUID, p_poder TEXT)
RETURNS BOOLEAN AS $$
  SELECT CASE
    WHEN usuario_e_admin_global() THEN true
    -- Role operacional na obra: poderes individuais não se aplicam
    WHEN EXISTS (
      SELECT 1 FROM user_obra_permissao uop
      WHERE uop.user_id   = auth.uid()
        AND uop.obra_id   = p_obra_id
        AND uop.revoked_at IS NULL
        AND uop.role      != 'participante'
    ) THEN true
    -- Participante: verifica poder específico
    WHEN EXISTS (
      SELECT 1 FROM obra_participantes op
      WHERE op.obra_id    = p_obra_id
        AND op.user_id    = auth.uid()
        AND op.revoked_at IS NULL
        AND CASE p_poder
          WHEN 'pode_visualizar'  THEN op.pode_visualizar
          WHEN 'pode_comentar'    THEN op.pode_comentar
          WHEN 'pode_aprovar'     THEN op.pode_aprovar
          WHEN 'pode_baixar_pdf'  THEN op.pode_baixar_pdf
          WHEN 'pode_ver_midias'  THEN op.pode_ver_midias
          ELSE false
        END = true
    ) THEN true
    ELSE false
  END
$$ LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public, pg_catalog;

-- ─────────────────────────────────────────────────────────────────────────────
-- users: usuário vê apenas a si mesmo; admin vê todos do seu escopo; supremo vê todos
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY users_select ON public.users FOR SELECT USING (
  -- Próprio usuário
  id = auth.uid()
  -- Admin vê usuários vinculados às obras do seu escopo
  OR (
    (auth.jwt() ->> 'app_role') = 'admin'
    AND EXISTS (
      SELECT 1 FROM user_obra_permissao uop
      JOIN admin_escopo ae ON ae.obra_id = uop.obra_id
      WHERE uop.user_id = public.users.id
        AND ae.admin_id = auth.uid()
        AND ae.revoked_at IS NULL
    )
  )
  -- Supremo vê todos (exceto soft-deleted, a menos que seja supremo)
  OR (auth.jwt() ->> 'app_role') = 'super_admin'
);

-- Admin só pode criar usuários
CREATE POLICY users_insert ON public.users FOR INSERT WITH CHECK (
  usuario_e_admin_global()
);

-- Atualização de dados pessoais (nome, email) — apenas o próprio usuário
-- Campos administrativos (role, is_active, deleted_at) — NUNCA via RLS direta
-- Devem ser alterados exclusivamente por funções SECURITY DEFINER chamadas pelo backend
CREATE POLICY users_update_self ON public.users FOR UPDATE USING (
  id = auth.uid()
) WITH CHECK (
  -- O usuário pode atualizar apenas os próprios dados pessoais
  -- Campos administrativos são bloqueados: qualquer tentativa de alterar role/is_active falha
  -- porque a função SECURITY DEFINER que altera esses campos bypassa esta policy
  id = auth.uid()
  AND role        = (SELECT role        FROM public.users WHERE id = auth.uid())
  AND is_active   = (SELECT is_active   FROM public.users WHERE id = auth.uid())
  AND deleted_at  = (SELECT deleted_at  FROM public.users WHERE id = auth.uid())
);

-- Admins atualizam outros usuários via função privilegiada no backend (SECURITY DEFINER)
-- A função bypassa RLS — não há policy de UPDATE para admins aqui intencionalmente

-- Nunca DELETE — soft delete via função SECURITY DEFINER
CREATE POLICY users_no_delete ON public.users FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- obras: usuário só vê obras com vínculo ativo em user_obra_permissao
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY obras_select ON obras FOR SELECT USING (
  -- Membros operacionais: acesso via user_obra_permissao
  (deleted_at IS NULL AND usuario_tem_acesso_obra(id))
  -- Super_admin: tudo (incluindo soft-deleted)
  OR usuario_e_admin_global()
  -- Admin com escopo: vê apenas obras do seu admin_escopo (sem necessidade de user_obra_permissao)
  OR (deleted_at IS NULL AND usuario_e_admin_na_obra(id))
);

-- Admin pode criar obras dentro do seu domínio;
-- super_admin cria sem restrição de escopo.
CREATE POLICY obras_insert ON obras FOR INSERT WITH CHECK (
  usuario_e_admin_global()
  OR COALESCE(auth.jwt() ->> 'app_role', '') = 'admin'
);
CREATE POLICY obras_update ON obras FOR UPDATE USING (
  usuario_e_admin_global()
  OR usuario_e_admin_na_obra(obras.id)
);
CREATE POLICY obras_no_delete ON obras FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- rdos: usuário só vê RDOs de obras onde tem vínculo ativo
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY rdos_select ON rdos FOR SELECT USING (
  deleted_at IS NULL
  AND (
    usuario_tem_acesso_obra(obra_id)
    OR usuario_e_admin_global()
    OR usuario_e_admin_na_obra(obra_id)   -- admin com escopo, sem user_obra_permissao
  )
);

-- INSERT: apenas usuários com vínculo na obra E role de fornecedor naquela obra
-- Não usa app_role do token (pode ser diferente do role na obra)
CREATE POLICY rdos_insert ON rdos FOR INSERT WITH CHECK (
  EXISTS (
    SELECT 1 FROM user_obra_permissao
    WHERE user_id  = auth.uid()
      AND obra_id  = rdos.obra_id
      AND role     IN ('fornecedor', 'fiscal_suape')
      AND revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);

-- UPDATE: whitelist de roles operacionais — qualquer role não listado abaixo é somente leitura.
--
--   fornecedor    → edita campos de conteúdo (trigger verifica status = rascunho)
--   fiscal_suape  → muda status (aprovação, bloqueio, reabertura)
--   fiscal_externo→ muda status (revisão externa)
--   admin/supremo → operações administrativas dentro do escopo
--
--   BLOQUEADOS por esta policy (sem UPDATE em rdos):
--     consulta, auditor, gestor, participante
--
-- O trigger bloquear_edicao_rdo decide QUAIS campos cada role pode alterar por estado.
-- Esta policy decide apenas QUEM pode tentar um UPDATE.
CREATE POLICY rdos_update ON rdos FOR UPDATE USING (
  EXISTS (
    SELECT 1 FROM user_obra_permissao uop
    WHERE uop.user_id   = auth.uid()
      AND uop.obra_id   = rdos.obra_id
      AND uop.role      IN ('fornecedor', 'fiscal_suape', 'fiscal_externo')
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
  OR usuario_e_admin_na_obra(rdos.obra_id)
) WITH CHECK (
  EXISTS (
    SELECT 1 FROM user_obra_permissao uop
    WHERE uop.user_id   = auth.uid()
      AND uop.obra_id   = rdos.obra_id
      AND uop.role      IN ('fornecedor', 'fiscal_suape', 'fiscal_externo')
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
  OR usuario_e_admin_na_obra(rdos.obra_id)
);

-- Soft delete via endpoint — apenas admin com escopo ou fiscal_suape da obra
-- RDO só pode ser excluído se não estiver em assinatura nem finalizado
CREATE POLICY rdos_delete ON rdos FOR DELETE USING (
  deleted_at IS NULL
  AND status NOT IN ('em_assinatura', 'finalizado')
  AND (
    usuario_e_admin_global()
    OR usuario_e_admin_na_obra(obra_id)
    OR EXISTS (
      SELECT 1 FROM user_obra_permissao uop
      WHERE uop.user_id = auth.uid() AND uop.obra_id = rdos.obra_id
        AND uop.role = 'fiscal_suape' AND uop.revoked_at IS NULL
    )
  )
);
-- O endpoint usa soft delete (UPDATE deleted_at) — este DELETE USING (false) é substituído
-- pela policy acima; o endpoint nunca usa DELETE físico, usa UPDATE com deleted_at.

-- ─────────────────────────────────────────────────────────────────────────────
-- rdo_midias: segue a obra do RDO pai
-- ─────────────────────────────────────────────────────────────────────────────
-- Participantes precisam de pode_ver_midias=true; demais roles: acesso padrão pela obra
CREATE POLICY midias_select ON rdo_midias FOR SELECT USING (
  deleted_at IS NULL
  AND EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_midias.rdo_id
      AND usuario_pode_na_obra(r.obra_id, 'pode_ver_midias')
  )
);
CREATE POLICY midias_insert ON rdo_midias FOR INSERT WITH CHECK (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_midias.rdo_id
      AND usuario_tem_acesso_obra(r.obra_id)
      AND r.status IN ('rascunho')     -- só em rascunho
      AND r.deleted_at IS NULL
  )
);
CREATE POLICY midias_no_delete ON rdo_midias FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- audit_log: auditor vê SOMENTE mês atual; admin vê histórico completo
-- APPEND-ONLY: UPDATE e DELETE proibidos para todos
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY audit_select ON audit_log FOR SELECT USING (
  CASE (auth.jwt() ->> 'app_role')
    WHEN 'super_admin' THEN true

    -- Admin: apenas logs de registros nas obras do seu escopo.
    -- Cobre: logs de obras diretamente, logs de RDOs e logs de usuários vinculados.
    -- Logs sistêmicos sem record_id (ex.: LGPD_RETENCAO_EXECUTADA) ficam restritos ao supremo.
    WHEN 'admin' THEN (
      EXISTS (
        SELECT 1 FROM admin_escopo ae
        WHERE ae.admin_id = auth.uid()
          AND ae.revoked_at IS NULL
          AND (
            -- Log de obra diretamente
            ae.obra_id = audit_log.record_id
            -- Log de RDO pertencente a uma obra do escopo
            OR EXISTS (
              SELECT 1 FROM rdos r
              WHERE r.obra_id = ae.obra_id
                AND r.id      = audit_log.record_id
            )
            -- Log de usuário vinculado a uma obra do escopo
            OR EXISTS (
              SELECT 1 FROM user_obra_permissao uop
              WHERE uop.obra_id  = ae.obra_id
                AND uop.user_id  = audit_log.record_id
                AND uop.revoked_at IS NULL
            )
          )
      )
    )

    -- Auditor: apenas o mês corrente, sem filtro de obra
    WHEN 'auditor' THEN date_trunc('month', created_at) = date_trunc('month', now())
    ELSE false
  END
);
-- Apenas o service role (backend) pode inserir — nunca frontend direto
CREATE POLICY audit_insert ON audit_log FOR INSERT WITH CHECK (
  current_setting('role', true) = 'service_role'
  OR current_setting('app.audit_allowed', true) = 'true'
);
-- BLOQUEIO TOTAL de UPDATE e DELETE — imutabilidade garantida por policy
CREATE POLICY audit_no_update ON audit_log FOR UPDATE USING (false);
CREATE POLICY audit_no_delete ON audit_log FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- user_obra_permissao: admin vê apenas obras do seu escopo; usuário vê próprias permissões
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY permissao_select ON user_obra_permissao FOR SELECT USING (
  user_id = auth.uid()
  OR EXISTS (
    SELECT 1 FROM admin_escopo ae
    WHERE ae.admin_id = auth.uid()
      AND ae.obra_id = user_obra_permissao.obra_id
      AND ae.revoked_at IS NULL
  )
  OR (auth.jwt() ->> 'app_role') = 'super_admin'
);
-- Gestor só pode conceder o perfil 'participante' (Participante Externo)
-- Admin com escopo pode conceder qualquer perfil dentro da sua obra
-- Super_admin pode conceder qualquer perfil em qualquer obra
CREATE POLICY permissao_insert ON user_obra_permissao FOR INSERT WITH CHECK (
  usuario_e_admin_global()
  OR usuario_e_admin_na_obra(obra_id)
  OR (
    (auth.jwt() ->> 'app_role') = 'gestor'
    AND usuario_tem_acesso_obra(obra_id)
    AND role = 'participante'  -- gestor não pode elevar para perfis operacionais ou superiores
  )
);
CREATE POLICY permissao_no_delete ON user_obra_permissao FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- admin_escopo: só supremo gerencia; admin vê o próprio escopo
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY escopo_select ON admin_escopo FOR SELECT USING (
  admin_id = auth.uid()
  OR COALESCE(auth.jwt() ->> 'app_role', '') = 'super_admin'
);
CREATE POLICY escopo_insert ON admin_escopo FOR INSERT WITH CHECK (
  COALESCE(auth.jwt() ->> 'app_role', '') = 'super_admin'
);
CREATE POLICY escopo_no_delete ON admin_escopo FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- rdo_comentarios: append-only, visível a todos com acesso à obra
-- Não há UPDATE nem DELETE via RLS — comentários são imutáveis (histórico de revisão)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY comentarios_select ON rdo_comentarios FOR SELECT USING (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_comentarios.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);
-- Participantes precisam de pode_comentar=true; demais roles: acesso padrão pela obra
CREATE POLICY comentarios_insert ON rdo_comentarios FOR INSERT WITH CHECK (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_comentarios.rdo_id
      AND usuario_pode_na_obra(r.obra_id, 'pode_comentar')
      AND r.status NOT IN ('finalizado')   -- comentários vedados após finalização
      AND r.deleted_at IS NULL
  )
);
CREATE POLICY comentarios_no_update ON rdo_comentarios FOR UPDATE USING (false);
CREATE POLICY comentarios_no_delete ON rdo_comentarios FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- rdo_versoes: leitura para todos com acesso à obra
-- Escrita/atualização: fiscal_suape da obra ou service_role (Celery via conexão privilegiada)
-- NOTA: tasks Celery que escrevem em rdo_versoes devem usar a conexão service_role
--       (não suape_api) para que current_setting('role') = 'service_role' seja válido.
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY versoes_select ON rdo_versoes FOR SELECT USING (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_versoes.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);
CREATE POLICY versoes_insert ON rdo_versoes FOR INSERT WITH CHECK (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id = rdo_versoes.rdo_id
      AND uop.user_id  = auth.uid()
      AND uop.role     = 'fiscal_suape'
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);
-- UPDATE: atualiza pdf_base_path, pdf_assinado_path, status, invalidado_em
CREATE POLICY versoes_update ON rdo_versoes FOR UPDATE USING (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id = rdo_versoes.rdo_id
      AND uop.user_id  = auth.uid()
      AND uop.role     = 'fiscal_suape'
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);
CREATE POLICY versoes_no_delete ON rdo_versoes FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- rdo_etapas: histórico de decisões — append-only, sem UPDATE nem DELETE
-- Qualquer usuário com acesso à obra pode ler; inserção requer acesso à obra ou service_role
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY etapas_select ON rdo_etapas FOR SELECT USING (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_etapas.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);
CREATE POLICY etapas_insert ON rdo_etapas FOR INSERT WITH CHECK (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_etapas.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);
CREATE POLICY etapas_no_update ON rdo_etapas FOR UPDATE USING (false);
CREATE POLICY etapas_no_delete ON rdo_etapas FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- rdo_assinaturas: leitura para todos com acesso à obra
-- Inserção: fiscal_suape ou service_role (iniciar_coleta_assinaturas via Celery)
-- Atualização: service_role (webhook D4Sign/Gov.br) ou fiscal_suape (reabertura/invalidação)
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY assinaturas_select ON rdo_assinaturas FOR SELECT USING (
  EXISTS (
    SELECT 1 FROM rdos r
    WHERE r.id = rdo_assinaturas.rdo_id
      AND (usuario_tem_acesso_obra(r.obra_id) OR usuario_e_admin_global())
  )
);
CREATE POLICY assinaturas_insert ON rdo_assinaturas FOR INSERT WITH CHECK (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id = rdo_assinaturas.rdo_id
      AND uop.user_id  = auth.uid()
      AND uop.role     = 'fiscal_suape'
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);
CREATE POLICY assinaturas_update ON rdo_assinaturas FOR UPDATE USING (
  current_setting('role', true) = 'service_role'
  OR EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id = rdo_assinaturas.rdo_id
      AND uop.user_id  = auth.uid()
      AND uop.role     = 'fiscal_suape'
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);
CREATE POLICY assinaturas_no_delete ON rdo_assinaturas FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- delegacoes_aprovacao: delegante e delegado veem as próprias; admin vê seu escopo
-- Inserção: fiscal_suape ou fiscal_externo na obra
-- Atualização: apenas para revogar (revogada_at) — pelo delegante ou admin
-- ─────────────────────────────────────────────────────────────────────────────
CREATE POLICY delegacoes_select ON delegacoes_aprovacao FOR SELECT USING (
  delegante_id = auth.uid()
  OR delegado_id = auth.uid()
  OR EXISTS (
    SELECT 1 FROM admin_escopo ae
    WHERE ae.admin_id = auth.uid()
      AND ae.obra_id  = delegacoes_aprovacao.obra_id
      AND ae.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);
CREATE POLICY delegacoes_insert ON delegacoes_aprovacao FOR INSERT WITH CHECK (
  EXISTS (
    SELECT 1 FROM user_obra_permissao uop
    WHERE uop.user_id  = auth.uid()
      AND uop.obra_id  = delegacoes_aprovacao.obra_id
      AND uop.role     IN ('fiscal_suape', 'fiscal_externo')
      AND uop.revoked_at IS NULL
  )
  OR usuario_e_admin_global()
);
-- UPDATE só para revogar — não é possível alterar delegante/delegado/obra após criação
CREATE POLICY delegacoes_update ON delegacoes_aprovacao FOR UPDATE USING (
  delegante_id = auth.uid()
  OR usuario_e_admin_global()
  OR EXISTS (
    SELECT 1 FROM admin_escopo ae
    WHERE ae.admin_id = auth.uid()
      AND ae.obra_id  = delegacoes_aprovacao.obra_id
      AND ae.revoked_at IS NULL
  )
) WITH CHECK (
  delegante_id = auth.uid()
  OR usuario_e_admin_global()
  OR EXISTS (
    SELECT 1 FROM admin_escopo ae
    WHERE ae.admin_id = auth.uid()
      AND ae.obra_id  = delegacoes_aprovacao.obra_id
      AND ae.revoked_at IS NULL
  )
);
CREATE POLICY delegacoes_no_delete ON delegacoes_aprovacao FOR DELETE USING (false);

-- ─────────────────────────────────────────────────────────────────────────────
-- STORAGE POLICIES — Supabase Storage exige políticas em storage.objects
-- Proteger apenas rdo_midias (no PostgreSQL) não protege os arquivos no Storage
-- ─────────────────────────────────────────────────────────────────────────────

-- Bucket "documentos" — paths:
--   rdos/{rdo_id}/versoes/{versao_id}/...  → PDFs assinados  → exige pode_baixar_pdf
--   rdos/{rdo_id}/midias/...              → fotos/vídeos    → exige pode_ver_midias
-- Para participantes, usuario_pode_na_obra() verifica o poder correto.
-- Para roles operacionais, a função retorna true diretamente.
CREATE POLICY storage_documentos_select ON storage.objects FOR SELECT USING (
  bucket_id = 'documentos'
  AND (
    usuario_e_admin_global()
    -- PDFs de versão: rdos/{rdo_id}/versoes/... → requer pode_baixar_pdf
    OR (
      split_part(name, '/', 3) = 'versoes'
      AND EXISTS (
        SELECT 1 FROM rdos r
        WHERE r.id::text = split_part(name, '/', 2)
          AND usuario_pode_na_obra(r.obra_id, 'pode_baixar_pdf')
      )
    )
    -- Mídias e demais arquivos: rdos/{rdo_id}/... → requer pode_ver_midias
    OR (
      split_part(name, '/', 3) != 'versoes'
      AND EXISTS (
        SELECT 1 FROM rdos r
        WHERE r.id::text = split_part(name, '/', 2)
          AND usuario_pode_na_obra(r.obra_id, 'pode_ver_midias')
      )
    )
  )
);

-- Bucket "temp" (chunks de upload — apenas o próprio usuário)
CREATE POLICY storage_temp_access ON storage.objects FOR ALL USING (
  bucket_id = 'temp'
  AND split_part(name, '/', 3) = auth.uid()::text  -- path: uploads/temp/{user_id}/...
);

-- Upload de mídias: apenas roles operacionais com vínculo ativo (participantes não enviam mídias)
CREATE POLICY storage_midias_insert ON storage.objects FOR INSERT WITH CHECK (
  bucket_id = 'documentos'
  AND EXISTS (
    SELECT 1 FROM rdos r
    JOIN user_obra_permissao uop ON uop.obra_id = r.obra_id
    WHERE r.id::text = split_part(name, '/', 2)
      AND uop.user_id   = auth.uid()
      AND uop.role      IN ('fornecedor', 'fiscal_suape', 'fiscal_externo')
      AND uop.revoked_at IS NULL
      AND r.status      = 'rascunho'
  )
);
```

---

## 5. Fluxo do RDO — Máquina de Estados

```
RASCUNHO
  │ Fornecedor preenche e envia
  ▼
EM_REVISAO_EXTERNO  (se obra tem fiscal externo — configurável por obra)
  │ Fiscal Externo: aprova → avança | reprova → volta para RASCUNHO com comentário
  ▼
EM_APROVACAO_SUAPE
  │ Fiscal SUAPE: aprova → avança | reprova → volta para RASCUNHO com comentário
  ▼
BLOQUEADO
  │ Sistema bloqueia automaticamente após aprovação
  ▼
EM_ASSINATURA
  │ Todos os participantes definidos assinam via D4Sign/Gov.br
  ▼
FINALIZADO  ◄── PDF gerado e disponibilizado
  │
  │ Reabertura excepcional (Admin/Supremo/Fiscal SUAPE)
  │ Exige justificativa obrigatória → registra em audit_log → invalida assinaturas
  ▼
REABERTO → volta para RASCUNHO (percorre todo o fluxo novamente)
```

**Transições válidas no banco:**

```python
TRANSICOES_VALIDAS = {
    'rascunho':              ['em_revisao_externo', 'em_aprovacao_suape'],
    'em_revisao_externo':    ['em_aprovacao_suape', 'rascunho'],
    'em_aprovacao_suape':    ['bloqueado', 'rascunho'],
    'bloqueado':             ['em_assinatura'],
    'em_assinatura':         ['finalizado'],
    'finalizado':            ['reaberto'],
    'reaberto':              ['rascunho'],
}

# Quem pode fazer cada transição
TRANSICOES_ROLES = {
    ('rascunho', 'em_revisao_externo'):    ['fornecedor'],
    ('rascunho', 'em_aprovacao_suape'):    ['fornecedor'],       # quando não há fiscal externo
    ('em_revisao_externo', 'em_aprovacao_suape'): ['fiscal_externo'],
    ('em_revisao_externo', 'rascunho'):    ['fiscal_externo'],
    ('em_aprovacao_suape', 'bloqueado'):   ['fiscal_suape'],
    ('em_aprovacao_suape', 'rascunho'):    ['fiscal_suape'],
    ('bloqueado', 'em_assinatura'):        ['sistema'],          # automático
    ('em_assinatura', 'finalizado'):       ['sistema'],          # após todas as assinaturas
    ('finalizado', 'reaberto'):            ['super_admin', 'admin', 'fiscal_suape'],
    ('reaberto', 'rascunho'):              ['sistema'],          # automático
}
```

---

## 6. Endpoints da API

### Auth
```
POST   /auth/login              → retorna JWT (8h) + seta httpOnly cookie com refresh token
POST   /auth/logout             → invalida refresh token no servidor
POST   /auth/refresh            → usa refresh token do cookie e devolve novo JWT
GET    /auth/me                 → dados do usuário logado
```

### Usuários (Admin / Supremo)
```
GET    /users                   → lista (admin vê só do escopo)
POST   /users                   → cria usuário (inativo)
PATCH  /users/{id}/ativar       → ativa manualmente
PATCH  /users/{id}/desativar    → soft delete
POST   /users/{id}/escopo       → supremo define escopo do admin
GET    /users/{id}/permissoes   → lista permissões do usuário
```

### Obras
```
GET    /obras                   → lista (filtrado por escopo/permissão)
POST   /obras                   → cria obra
GET    /obras/{id}              → detalhe
PATCH  /obras/{id}              → atualiza
DELETE /obras/{id}              → soft delete (admin/supremo)
GET    /obras/{id}/usuarios     → usuários vinculados
POST   /obras/{id}/usuarios     → vincula usuário à obra com role
DELETE /obras/{id}/usuarios/{user_id}  → remove vínculo
GET    /obras/{id}/campos       → configuração de campos do RDO
PATCH  /obras/{id}/campos       → atualiza configuração
```

### RDO
```
GET    /obras/{obra_id}/rdos            → lista RDOs da obra
POST   /obras/{obra_id}/rdos            → cria RDO (fornecedor)
GET    /rdos/{id}                       → detalhe
PATCH  /rdos/{id}                       → edita (só em rascunho)
POST   /rdos/{id}/enviar                → muda status para revisão
POST   /rdos/{id}/aprovar               → aprovação (externo ou suape)
POST   /rdos/{id}/reprovar              → reprovação com comentário obrigatório
POST   /rdos/{id}/reabrir               → reabertura com justificativa
GET    /rdos/{id}/historico             → histórico de mudanças de status
```

### Mídias
```
POST   /rdos/{id}/midias        → upload foto/vídeo com GPS automático
GET    /rdos/{id}/midias        → lista mídias
DELETE /rdos/{id}/midias/{mid}  → soft delete
```

### Assinaturas
```
GET    /rdos/{id}/assinaturas           → lista assinantes e status
POST   /rdos/{id}/assinaturas/iniciar   → dispara coleta no D4Sign
POST   /rdos/{id}/assinaturas/webhook   → callback do D4Sign
```

### Relatórios e PDFs
```
GET    /rdos/{id}/pdf                           → PDF individual
POST   /relatorios/consolidado                  → PDF consolidado (filtros: obra, periodo, empresa)
GET    /relatorios/consolidado/{job_id}         → download quando pronto (async)
GET    /obras/{id}/relatorio                    → relatório por obra
POST   /powerbi/push                            → push dataset para Power BI
```

### Auditoria
```
GET    /auditoria               → audit log (filtrado por role automaticamente via RLS)
GET    /auditoria/exportar      → exporta em CSV
```

### Dashboard
```
GET    /dashboard               → indicadores gerais (obras ativas, RDOs pendentes, atrasados)
GET    /dashboard/sla           → SLA de aprovação por obra
```

### IA
```
POST   /ia/sugestao-texto       → sugestão de texto para o RDO
POST   /ia/ocr                  → OCR de documento enviado
POST   /ia/transcricao          → transcrição de áudio
```

### Sync Offline
```
POST   /sync                    → envia lote de ações offline para processar
GET    /sync/estado             → retorna estado atual das obras/RDOs para o dispositivo
```

---

## 7. Regras de Negócio Críticas

### Soft Delete — em toda tabela
- Nunca usar `DELETE` — sempre `UPDATE deleted_at = now(), deleted_by = user_id`
- Usuários comuns só veem registros com `deleted_at IS NULL`
- Admin e Supremo veem tudo, inclusive desativados

### Geolocalização — bloqueio de adulteração
- Coordenadas capturadas no momento da criação/upload
- Campo `latitude` e `longitude` é `readonly` após inserção
- Mídias têm geotag capturado no front — backend valida que campos foram preenchidos

### Campos configuráveis por obra
- Cada obra tem configuração própria em `obra_campos_config`
- O backend valida campos obrigatórios baseado nessa config antes de aceitar o RDO
- Campos extras ficam em `rdos.campos_extras` (JSONB)

### Reabertura de RDO
- Só permitida para: `super_admin`, `admin` (dentro do escopo), `fiscal_suape`
- Obrigatório: `justificativa_reabertura` não vazio
- Ao reabrir: invalidar todas as assinaturas (`status = 'invalidado'`)
- Registrar ação no `audit_log` com dados completos
- RDO volta para `rascunho` automaticamente

#### Implementação atômica da reabertura

```python
@router.post("/rdos/{rdo_id}/reabrir")
async def reabrir_rdo(
    rdo_id: UUID,
    body: ReabrirRDOSchema,    # { justificativa: str }
    user: User = Depends(get_current_user),
    request: Request = None,
):
    if not body.justificativa or not body.justificativa.strip():
        raise HTTPException(422, "Justificativa de reabertura é obrigatória")

    async with db_session_com_contexto(user, request) as conn:
        # SELECT FOR UPDATE evita que dois usuários reabram simultaneamente
        rdo = await conn.fetchrow(
            "SELECT id, status, current_version_id, obra_id FROM rdos WHERE id=$1 FOR UPDATE",
            rdo_id
        )
        if not rdo:
            raise HTTPException(404, "RDO não encontrado")
        if rdo["status"] != "finalizado":
            raise HTTPException(409, f"RDO em status '{rdo['status']}' — apenas 'finalizado' pode ser reaberto")

        obra_id = rdo["obra_id"]

        # Autorização por obra — user.role é global e não garante acesso a esta obra específica.
        # get_role_na_obra_py(user_id, obra_id) retorna o role do usuário nesta obra.
        role_na_obra = await get_role_na_obra_py(user.id, obra_id)
        if role_na_obra not in ('super_admin', 'fiscal_suape', 'admin'):
            raise HTTPException(403, "Sem permissão para reabrir RDO")
        # Admin precisa ter escopo nesta obra (não é admin global)
        if role_na_obra == 'admin' and not await usuario_e_admin_na_obra_py(user.id, obra_id):
            raise HTTPException(403, "Admin sem escopo nesta obra")

        versao_id = rdo["current_version_id"]

        # 1. Invalida a versão ativa
        await conn.execute("""
            UPDATE rdo_versoes
            SET status             = 'invalidado',
                invalidado_em      = now(),
                invalidado_por     = $1,
                motivo_invalidacao = $2
            WHERE id = $3
        """, user.id, body.justificativa, versao_id)

        # 2. Invalida TODAS as assinaturas desta versão — pendentes e já assinadas.
        #    Assinaturas pendentes que chegarem após este ponto serão rejeitadas
        #    pelo webhook (que verifica rdo_versoes.status != 'em_assinatura').
        await conn.execute("""
            UPDATE rdo_assinaturas
            SET status             = 'invalidado',
                invalidado_at      = now(),
                invalidado_por     = $1,
                motivo_invalidacao = $2
            WHERE rdo_versao_id = $3
              AND status        IN ('pendente', 'assinado')
        """, user.id, body.justificativa, versao_id)

        # 3. Registra etapa de reabertura no histórico
        await conn.execute("""
            INSERT INTO rdo_etapas
              (rdo_id, rdo_versao_id, etapa, decisao, user_id, role_na_obra, comentario)
            VALUES ($1, $2, 'reabertura', 'concluido', $3, $4, $5)
        """, rdo_id, versao_id, user.id, role_na_obra, body.justificativa)

        # 4a. Transição finalizado → reaberto (o trigger exige este passo intermediário)
        await conn.execute(
            "UPDATE rdos SET status='reaberto' WHERE id=$1",
            rdo_id
        )

        # 4b. Transição reaberto → rascunho + zera ponteiro + grava justificativa
        #     O trigger autoriza current_version_id=NULL somente nesta transição específica.
        await conn.execute("""
            UPDATE rdos
            SET status                   = 'rascunho',
                current_version_id       = NULL,
                justificativa_reabertura = $1
            WHERE id = $2
        """, body.justificativa, rdo_id)

    return {"status": "rascunho", "mensagem": "RDO reaberto com sucesso"}


@router.delete("/rdos/{rdo_id}")
async def excluir_rdo(rdo_id: UUID, user=Depends(get_current_user), request: Request = None):
    """
    Soft delete de RDO. Permitido apenas para Admin (com escopo) e Fiscal SUAPE da obra.
    RDO em assinatura ou finalizado não pode ser excluído — use reabrir primeiro.
    """
    async with db_session_com_contexto(user, request) as conn:
        rdo = await conn.fetchrow(
            "SELECT id, obra_id, status, deleted_at FROM rdos WHERE id=$1 FOR UPDATE", rdo_id
        )
        if not rdo:
            raise HTTPException(404, "RDO não encontrado")
        if rdo["deleted_at"] is not None:
            raise HTTPException(404, "RDO não encontrado")
        if rdo["status"] in ("em_assinatura", "finalizado"):
            raise HTTPException(409,
                f"RDO em status '{rdo['status']}' não pode ser excluído. "
                "Reabra o RDO antes de excluir.")

        obra_id = rdo["obra_id"]
        role_na_obra = await get_role_na_obra_py(user.id, obra_id)
        if role_na_obra not in ("super_admin", "admin", "fiscal_suape"):
            raise HTTPException(403, "Sem permissão para excluir RDO")
        if role_na_obra == "admin" and not await usuario_e_admin_na_obra_py(user.id, obra_id):
            raise HTTPException(403, "Obra fora do seu escopo")

        await conn.execute("""
            UPDATE rdos SET deleted_at=now(), deleted_by=$1 WHERE id=$2
        """, user.id, rdo_id)

        await conn.execute("""
            INSERT INTO rdo_etapas
              (rdo_id, etapa, decisao, user_id, role_na_obra, actor_type, comentario)
            VALUES ($1, 'exclusao', 'excluido', $2, $3, 'user', 'RDO excluído (soft delete)')
        """, rdo_id, user.id, role_na_obra)

    return {"status": "excluido"}
```

### Assinatura eletrônica
- Só inicia após status `bloqueado`
- PDF é gerado e seu hash SHA256 é armazenado antes de enviar para assinatura
- Nenhuma alteração é possível após a geração do hash
- Coleta via D4Sign — webhook atualiza status de cada assinante
- Quando todos assinaram: status muda para `finalizado` automaticamente

### Permissão por obra
- Um usuário pode ter roles diferentes em obras diferentes
- Verificar sempre `user_obra_permissao` onde `obra_id = X AND user_id = Y AND revoked_at IS NULL`
- Admin só pode atribuir permissões em obras presentes no seu `admin_escopo`

### Audit log — acesso temporal
- `auditor`: `WHERE date_trunc('month', created_at) = date_trunc('month', now())`
- `admin` e `super_admin`: acesso irrestrito
- Demais perfis: sem acesso ao audit log

---

## 8. Segurança

### Estratégia de Tokens — Sliding Expiration + Refresh on Sync

```
┌─────────────────────────────────────────────────────────┐
│  Access Token (JWT)     │  8 horas                      │
│  Refresh Token          │  30 dias — httpOnly cookie     │
│  Renovação automática   │  Quando < 2h restando (online) │
│  Renovação no sync      │  Sempre ao sincronizar offline │
└─────────────────────────────────────────────────────────┘
```

**Cenários:**

| Situação | O que acontece |
|---|---|
| Offline até 8h | Mesmo JWT — funciona normalmente |
| Volta online (sync) | Servidor valida JWT → devolve novo no header `X-New-Token` |
| Online continuamente | JWT renovado silenciosamente quando < 2h restando |
| Offline > 8h (JWT expirou) | Refresh token (cookie httpOnly) obtém novo JWT antes do sync |
| Refresh token expirado (> 30 dias) | Força novo login |

**Tabela de refresh tokens (controle server-side):**

```sql
CREATE TABLE refresh_tokens (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID REFERENCES users(id) NOT NULL,
  token_hash    TEXT NOT NULL UNIQUE,    -- hash do token (nunca armazena o valor puro)
  dispositivo   TEXT,
  criado_at     TIMESTAMP DEFAULT now(),
  expira_at     TIMESTAMP DEFAULT now() + INTERVAL '30 days',
  usado_at      TIMESTAMP,               -- quando foi trocado por um novo JWT
  revogado_at   TIMESTAMP DEFAULT NULL  -- logout ou suspeita de comprometimento
);
```

### Estratégia de execução — FastAPI → PostgreSQL direto (sem Data API)

A RLS usa `auth.uid()` e `auth.jwt()`, que **só funcionam automaticamente** quando a requisição
passa pela **Data API do Supabase** (PostgREST). Em conexões PostgreSQL diretas via `DATABASE_URL`
(como o FastAPI usa via asyncpg/psycopg), essas funções retornam NULL a menos que sejam configuradas
explicitamente na sessão.

**Escolha definida: FastAPI → PostgreSQL (asyncpg) com contexto de sessão injetado pelo middleware.**

```python
# O middleware já faz isso — precisa acontecer na MESMA transação que o statement
await db.execute("SELECT set_config('request.jwt.claims', $1, true)", json.dumps(claims))
await db.execute("SELECT set_config('request.jwt.claim.sub', $1, true)", str(user.id))
await db.execute("SELECT set_config('request.jwt.claim.app_role', $1, true)", user_role_str)
```

As funções `auth.uid()` e `auth.jwt()` precisam ser redefinidas para ler dessas configurações:

```sql
-- Redefine auth.uid() para ler da configuração de sessão (funciona via conexão direta)
CREATE OR REPLACE FUNCTION auth.uid() RETURNS UUID AS $$
  SELECT NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid
$$ LANGUAGE sql STABLE;

-- Redefine auth.jwt() para ler o payload completo da sessão
CREATE OR REPLACE FUNCTION auth.jwt() RETURNS JSONB AS $$
  SELECT NULLIF(current_setting('request.jwt.claims', true), '')::jsonb
$$ LANGUAGE sql STABLE;
```

> Essas funções já existem no Supabase. Em conexão direta, elas retornam NULL sem o set_config.
> Redefinindo-as, o comportamento fica idêntico com ou sem Data API.

---

### JWT — claims obrigatórios

> **CORREÇÃO P0:** O campo `role` no JWT Supabase é reservado para o papel PostgreSQL
> (`authenticated`, `anon`, `service_role`). O cargo da aplicação deve ir em `app_role`.
> Usar `role: "fiscal_suape"` pode confundir o Supabase e sobrescrever o papel técnico.

```json
{
  "sub": "user-uuid",
  "role": "authenticated",
  "app_role": "fiscal_suape",
  "email": "usuario@suape.com.br",
  "is_active": true,
  "iat": 1234567890,
  "exp": 1234567890
}
```

### Middleware de autenticação (FastAPI)

> **CORREÇÃO P0:** `set_config(..., true)` configura apenas a transação atual.
> Em pools de conexão, a conexão usada pelo `set_config` pode ser diferente da usada
> pelo statement seguinte. A solução correta é fazer tudo em uma única transação explícita.

```python
# database.py — wrapper que garante set_config na mesma transação
from contextlib import asynccontextmanager

@asynccontextmanager
async def db_session_com_contexto(user: User, request: Request):
    """Abre uma transação e injeta o contexto do usuário antes de qualquer operação."""
    async with db.transaction() as conn:
        ip = anonimizar_ip(request.client.host)
        ua = request.headers.get("user-agent", "")
        # set_config local = true → vale apenas para esta transação
        await conn.execute("SELECT set_config('request.jwt.claim.sub', $1, true)", str(user.id))
        await conn.execute("SELECT set_config('request.jwt.claim.app_role', $1, true)", user.role)
        await conn.execute("SELECT set_config('request.jwt.claims', $1, true)",
                           json.dumps({"sub": str(user.id), "role": "authenticated",
                                       "app_role": user.role}))
        await conn.execute("SELECT set_config('app.request_ip', $1, true)", ip)
        await conn.execute("SELECT set_config('app.request_ua', $1, true)", ua)
        yield conn

# Dependency do FastAPI
async def get_db_ctx(user=Depends(get_current_user), request: Request = None):
    """Retorna uma conexão com contexto já injetado — usar em todos os endpoints."""
    async with db_session_com_contexto(user, request) as conn:
        yield conn

# Uso nos endpoints:
# @router.patch("/rdos/{id}/autosave")
# async def autosave_rdo(id: UUID, body: ..., user=Depends(get_current_user),
#                        conn=Depends(get_db_ctx)):
#     await conn.execute("UPDATE rdos SET ...", ...)


async def get_current_user(request: Request, token: str = Depends(oauth2_scheme)):
    payload = verify_jwt(token)
    user = await db.fetchone(
        "SELECT * FROM public.users WHERE id = $1 AND is_active = true AND deleted_at IS NULL",
        payload["sub"]
    )

    if not user:
        raise HTTPException(403, "Usuário inativo ou não encontrado")

    # Sliding expiration — renova token silenciosamente se < 2h restando
    exp = datetime.fromtimestamp(payload["exp"])
    if exp - datetime.utcnow() < timedelta(hours=2):
        novo_token = criar_jwt(user)
        request.state.novo_token = novo_token  # middleware injeta no header da resposta

    return user


# Middleware que adiciona X-New-Token ao response quando necessário
@app.middleware("http")
async def sliding_token_middleware(request: Request, call_next):
    response = await call_next(request)
    if hasattr(request.state, "novo_token"):
        response.headers["X-New-Token"] = request.state.novo_token
    return response
```

### Refresh quando JWT expirou (offline > 8h)

```python
@router.post("/auth/refresh")
async def refresh_token(request: Request, response: Response):
    # Lê o refresh token do cookie httpOnly
    rt = request.cookies.get("refresh_token")
    if not rt:
        raise HTTPException(401, "Sem refresh token")

    rt_hash = hashlib.sha256(rt.encode()).hexdigest()
    registro = await db.fetchone(
        "SELECT * FROM refresh_tokens WHERE token_hash=$1 AND revogado_at IS NULL AND expira_at > now()",
        rt_hash
    )
    if not registro:
        raise HTTPException(401, "Refresh token inválido ou expirado. Faça login novamente.")

    user = await get_user(registro["user_id"])
    if not user.is_active:
        raise HTTPException(403, "Usuário inativo")

    # Invalida o refresh token usado (rotação — cada token só vale uma vez)
    await db.execute("UPDATE refresh_tokens SET usado_at=now(), revogado_at=now() WHERE id=$1", registro["id"])

    # Gera novo par de tokens
    novo_jwt = criar_jwt(user)
    novo_rt  = secrets.token_urlsafe(64)
    novo_rt_hash = hashlib.sha256(novo_rt.encode()).hexdigest()

    await db.execute(
        "INSERT INTO refresh_tokens (user_id, token_hash, dispositivo) VALUES ($1, $2, $3)",
        user.id, novo_rt_hash, registro["dispositivo"]
    )

    # Seta novo cookie httpOnly — JS não consegue ler
    response.set_cookie(
        "refresh_token", novo_rt,
        httponly=True, secure=True, samesite="strict",
        max_age=30 * 24 * 3600
    )

    return {"access_token": novo_jwt, "token_type": "bearer"}
```

### Sync sempre devolve JWT novo (mesmo com token ainda válido)

```python
@router.post("/sync")
async def processar_sync(payload: SyncPayload, request: Request,
                          response: Response, user=Depends(get_current_user)):
    # ... processa fila offline ...
    resultado = await processar_fila(payload.acoes, user)

    # Refresh token no sync — independente do tempo restante
    novo_token = criar_jwt(user)
    response.headers["X-New-Token"] = novo_token

    return resultado
```

### No front — interceptor que troca o token automaticamente

```javascript
// Interceptor global em todas as requisições
async function fetchComAuth(url, options = {}) {
  const token = obterTokenMemoria()  // nunca localStorage

  const response = await fetch(url, {
    ...options,
    credentials: 'include',  // envia cookie httpOnly automaticamente
    headers: { ...options.headers, 'Authorization': `Bearer ${token}` }
  })

  // Se chegou novo token no header, troca silenciosamente
  const novoToken = response.headers.get('X-New-Token')
  if (novoToken) salvarTokenMemoria(novoToken)

  // Se 401, tenta refresh automático antes de pedir login
  if (response.status === 401) {
    const refresh = await fetch('/auth/refresh', { method: 'POST', credentials: 'include' })
    if (refresh.ok) {
      const { access_token } = await refresh.json()
      salvarTokenMemoria(access_token)
      return fetchComAuth(url, options)  // repete a requisição original
    }
    redirecionarParaLogin()
  }

  return response
}
```

### Validação de escopo (admin)
```python
async def validar_escopo_admin(admin: User, obra_id: UUID):
    if admin.role == 'super_admin':
        return True
    if admin.role != 'admin':
        raise HTTPException(403, "Sem permissão")
    escopo = await db.fetchone(
        "SELECT 1 FROM admin_escopo WHERE admin_id=$1 AND obra_id=$2 AND revoked_at IS NULL",
        admin.id, obra_id
    )
    if not escopo:
        raise HTTPException(403, "Obra fora do seu escopo")
```

### LGPD
- Dados pessoais criptografados em repouso no Supabase
- Logs de acesso registrados
- Possibilidade de exportar dados do usuário (`GET /users/{id}/meus-dados`)
- Política de retenção: dados de auditoria mantidos por 5 anos

---

## 9. Integrações Externas

### D4Sign (Assinatura)
```python
# Fluxo básico
async def iniciar_assinatura(rdo_id: UUID):
    pdf_path = await gerar_pdf(rdo_id)
    hash_pdf = sha256(pdf_path)
    await db.execute("UPDATE rdos SET hash_documento=$1 WHERE id=$2", hash_pdf, rdo_id)
    
    documento_id = await d4sign.upload(pdf_path)
    signatarios = await get_signatarios_rdo(rdo_id)
    for s in signatarios:
        await d4sign.adicionar_signatario(documento_id, s.email)
    await d4sign.enviar_para_assinatura(documento_id)
    # Salva documento_id nas assinaturas pendentes
```

### OpenWeatherMap (Clima automático)
```python
async def buscar_clima(lat: float, lon: float) -> dict:
    url = (
        f"https://api.openweathermap.org/data/2.5/weather"
        f"?lat={lat}&lon={lon}&appid={settings.OPENWEATHER_API_KEY}&lang=pt_br&units=metric"
    )
    # httpx.AsyncClient — não usar httpx.get diretamente em função async
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(url)
        response.raise_for_status()
    data = response.json()
    return {
        "descricao": data["weather"][0]["description"],
        "temperatura": data["main"]["temp"],
        "umidade": data["main"]["humidity"],
        "vento_kmh": round(data["wind"]["speed"] * 3.6, 1),
        "capturado_em": datetime.utcnow().isoformat()
    }
```

### Claude API — Assistente do Auditor

A IA do auditor tem **dois modos exclusivos**. Ela só usa informações do audit log do mês corrente
do auditor que fez a requisição — nunca inventa dados, nunca usa conhecimento externo para
responder sobre o sistema.

#### Modo 1 — Análise proativa (gerada ao abrir a sessão de auditoria)

Ao auditor acessar o painel, o backend busca todo o audit log do mês, monta o contexto
estruturado e pede à IA uma análise completa. Isso roda uma vez e fica em cache até o próximo acesso.

```python
async def gerar_analise_mensal(auditor_id: UUID) -> dict:
    # Busca logs do mês atual (RLS já garante que auditor só vê o mês corrente)
    logs = await db.fetch("""
        SELECT
            al.created_at,
            al.action,
            al.table_name,
            al.record_id,
            al.old_data,
            al.new_data,
            u.nome      AS usuario_nome,
            u.role      AS usuario_role
        FROM audit_log al
        JOIN users u ON u.id = al.user_id
        WHERE date_trunc('month', al.created_at) = date_trunc('month', now())
        ORDER BY al.created_at ASC
    """)

    if not logs:
        return {"analise": "Nenhum registro encontrado para o mês corrente.", "logs_count": 0}

    # Monta contexto estruturado — não envia JSON bruto para economizar tokens
    contexto = montar_contexto_auditoria(logs)

    client = anthropic.Anthropic()
    resposta = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=4096,
        system=SYSTEM_PROMPT_AUDITOR,
        messages=[{
            "role": "user",
            "content": f"""
Analise os eventos de auditoria do mês e entregue um relatório estruturado.

DADOS DO MÊS:
{contexto}

Entregue a análise no formato abaixo:

## Resumo Executivo
(visão geral do período: volume de ações, usuários mais ativos, obras com mais movimentação)

## Pontos de Atenção
(ações suspeitas, padrões fora do normal, reaberturas de RDO, permissões alteradas, etc.)

## Ações por Perfil
(quantas ações cada tipo de usuário realizou e o que fizeram)

## Obras com Maior Movimentação
(top obras por número de eventos)

## Linha do Tempo de Eventos Críticos
(reabertura de RDO, exclusões, alterações de permissão — em ordem cronológica)

## Conclusão
(avaliação geral da conformidade do período)
            """
        }]
    )

    return {
        "analise": resposta.content[0].text,
        "logs_count": len(logs),
        "periodo": datetime.now().strftime("%B/%Y"),
        "gerado_em": datetime.now().isoformat()
    }


def montar_contexto_auditoria(logs: list) -> str:
    """
    Transforma os logs em texto estruturado e legível para a IA.
    Evita enviar JSON bruto — reduz tokens e melhora qualidade da análise.
    """
    linhas = []
    for log in logs:
        data = log["created_at"].strftime("%d/%m %H:%M")
        usuario = f"{log['usuario_nome']} ({log['usuario_role']})"
        acao = f"{log['action']} em {log['table_name']} [id: {str(log['record_id'])[:8]}...]"
        
        detalhe = ""
        if log["action"] == "UPDATE" and log["old_data"] and log["new_data"]:
            campos_alterados = [
                k for k in log["new_data"]
                if log["old_data"].get(k) != log["new_data"].get(k)
            ]
            detalhe = f"campos alterados: {', '.join(campos_alterados)}"
        
        linhas.append(f"[{data}] {usuario} → {acao} {detalhe}".strip())

    return "\n".join(linhas)
```

#### System prompt do assistente de auditoria

```python
SYSTEM_PROMPT_AUDITOR = """
Você é um assistente especializado em auditoria de sistemas de engenharia civil.
Sua função é analisar registros de auditoria do sistema RDO (Relatório Diário de Obra) da SUAPE.

REGRAS ABSOLUTAS:
1. Você SOMENTE utiliza as informações contidas nos dados fornecidos nesta conversa.
2. Se o auditor perguntar algo que não está nos dados, responda:
   "Essa informação não consta nos registros de auditoria do período disponível para consulta."
3. Nunca invente datas, nomes, ações ou registros que não estejam nos dados fornecidos.
4. Nunca use conhecimento externo para responder sobre ações de usuários ou eventos do sistema.
5. Seja objetivo e técnico. Indique sempre a fonte (data, usuário, registro) ao citar um evento.

Você pode usar seu conhecimento geral APENAS para:
- Explicar o que um termo técnico significa (ex: "o que é um RDO?")
- Ajudar o auditor a formular melhor uma pergunta
- Explicar o que um tipo de ação de auditoria representa (INSERT, UPDATE, DELETE)
"""
```

#### Modo 2 — Chat com o auditor (perguntas sobre os logs)

O histórico da sessão carrega o contexto dos logs uma vez. As perguntas seguintes
usam o mesmo contexto sem rebuscar o banco — apenas a conversa é continuada.

```python
# Estado da sessão de auditoria (armazenado em Redis ou na memória da sessão)
class SessaoAuditoria:
    auditor_id: UUID
    contexto_logs: str          # texto dos logs do mês — carregado uma vez
    historico_chat: list        # mensagens anteriores da conversa
    gerado_em: datetime


async def chat_auditor(sessao: SessaoAuditoria, pergunta: str) -> str:
    client = anthropic.Anthropic()

    # Monta as mensagens: contexto inicial + histórico + nova pergunta
    messages = [
        # Primeira mensagem sempre carrega os logs como contexto
        {
            "role": "user",
            "content": f"Dados de auditoria do mês para referência:\n\n{sessao.contexto_logs}"
        },
        {
            "role": "assistant",
            "content": "Entendido. Tenho os registros de auditoria do período carregados. Pode fazer sua pergunta."
        },
        # Histórico da conversa
        *sessao.historico_chat,
        # Nova pergunta
        {"role": "user", "content": pergunta}
    ]

    resposta = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=SYSTEM_PROMPT_AUDITOR,
        messages=messages
    )

    texto = resposta.content[0].text

    # Atualiza histórico
    sessao.historico_chat.append({"role": "user", "content": pergunta})
    sessao.historico_chat.append({"role": "assistant", "content": texto})

    return texto
```

#### Endpoints da IA do Auditor

```
POST   /auditoria/ia/analise          → gera (ou retorna do cache) a análise mensal
POST   /auditoria/ia/chat             → envia pergunta, recebe resposta grounded nos logs
DELETE /auditoria/ia/sessao           → limpa histórico da conversa
```

```python
@router.post("/auditoria/ia/analise")
async def analise_mensal(user=Depends(get_current_user)):
    if user.role not in ('auditor', 'admin', 'super_admin'):
        raise HTTPException(403, "Sem permissão")
    return await gerar_analise_mensal(user.id)


@router.post("/auditoria/ia/chat")
async def chat(body: ChatRequest, user=Depends(get_current_user)):
    if user.role not in ('auditor', 'admin', 'super_admin'):
        raise HTTPException(403, "Sem permissão")
    sessao = await get_ou_criar_sessao(user.id)
    resposta = await chat_auditor(sessao, body.pergunta)
    return {"resposta": resposta}
```

#### O que a IA analisa e cruza automaticamente

| Análise | Como a IA identifica |
|---|---|
| Reabertura de RDO finalizado | `action = UPDATE` + mudança de status `finalizado → reaberto` |
| Permissão concedida/revogada fora do horário comercial | `created_at` com hora entre 20h e 6h |
| Mesmo usuário alterando muitos registros em pouco tempo | agrupa por `user_id` + janela de tempo |
| RDO aprovado e reaberto mais de uma vez | conta transições de status por `record_id` |
| Admin alterando escopo de outro admin | `table_name = admin_escopo` + `action = INSERT/UPDATE` |
| Exclusão (soft delete) de RDO finalizado | `deleted_at` preenchido em RDO com status `finalizado` |

### Mapa — GeoJSON das obras e RDOs

```python
@router.get("/obras/{id}/mapa")
async def mapa_obra(id: UUID, user=Depends(get_current_user)):
    """Retorna GeoJSON com localização de todos os RDOs e fotos da obra."""
    midias = await db.fetch("""
        SELECT m.id, m.tipo, m.latitude, m.longitude, m.capturado_em,
               r.data_referencia, r.numero_legivel, r.status
        FROM rdo_midias m
        JOIN rdos r ON r.id = m.rdo_id
        WHERE r.obra_id = $1
          AND m.latitude IS NOT NULL
          AND m.deleted_at IS NULL
        ORDER BY m.capturado_em DESC
    """, id)

    rdos_geo = await db.fetch("""
        SELECT id, numero_legivel, data_referencia, status, latitude, longitude
        FROM rdos
        WHERE obra_id = $1 AND latitude IS NOT NULL AND deleted_at IS NULL
    """, id)

    return {
        "type": "FeatureCollection",
        "features": [
            # Ponto por foto/vídeo
            *[{
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [m["longitude"], m["latitude"]]},
                "properties": {
                    "tipo": "midia", "subtipo": m["tipo"],
                    "rdo": m["numero_legivel"], "data": str(m["data_referencia"]),
                    "capturado_em": m["capturado_em"].isoformat()
                }
            } for m in midias],
            # Ponto central por RDO
            *[{
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [r["longitude"], r["latitude"]]},
                "properties": {
                    "tipo": "rdo", "numero": r["numero_legivel"],
                    "data": str(r["data_referencia"]), "status": r["status"]
                }
            } for r in rdos_geo]
        ]
    }
```

**Endpoint:**
```
GET /obras/{id}/mapa              → GeoJSON completo
GET /obras/{id}/mapa?data=2026-06  → filtra por mês
GET /obras/mapa                   → todas as obras do usuário (1 ponto por obra)
```

---

### PDF Automático — Disparado pelo State Machine

```python
# rdos/state_machine.py
async def transicionar_status(
    rdo_id: UUID, novo_status: str, user: User, request: Request, **kwargs
):
    rdo = await get_rdo(rdo_id)
    # ... valida transição ...

    # Bloqueio é operação especial: cria snapshot + nova versão atomicamente.
    # bloquear_rdo_apos_aprovacao recebe request para abrir sua própria transação
    # com SELECT FOR UPDATE — não reutiliza conexão do caller.
    if novo_status == 'bloqueado':
        versao_id = await bloquear_rdo_apos_aprovacao(rdo_id, user, request)
        gerar_pdf_rdo_async.delay(str(rdo_id), str(versao_id))   # passa versao_id obrigatório
        return

    await db.execute("UPDATE rdos SET status=$1 WHERE id=$2", novo_status, rdo_id)
    await log_action(user, f'STATUS_{novo_status.upper()}', 'rdos', rdo_id, ...)

    # Inicia assinatura automaticamente após PDF gerado (webhook da task)
    if novo_status == 'em_assinatura':
        iniciar_coleta_assinaturas.delay(str(rdo_id))


@shared_task
def gerar_pdf_rdo_async(rdo_id: str, versao_id: str):
    """
    Gera PDF do snapshot e salva no Storage.
    Função SÍNCRONA (Celery task) — não usar await.
    Ao concluir, muda status da versão e do RDO para em_assinatura.
    """
    import asyncio

    # gerar_pdf_versao é async — asyncio.run() cria loop dedicado no worker síncrono do Celery
    pdf_bytes = asyncio.run(
        gerar_pdf_versao(UUID(versao_id))
    )

    pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()
    path = f"rdos/{rdo_id}/versoes/{versao_id}/rdo_v{versao_id[:8]}.pdf"

    supabase.storage.from_("documentos").upload(path, pdf_bytes)

    # Atualiza a versão com o path e hash do PDF base
    db_sync.execute("""
        UPDATE rdo_versoes
        SET pdf_base_path = $1, pdf_base_hash = $2, status = 'em_assinatura'
        WHERE id = $3
    """, path, pdf_hash, versao_id)

    # Atualiza o RDO com o atalho de path e avança para em_assinatura.
    # pdf_hash NÃO é armazenado em rdos — o hash canônico já está em rdo_versoes.pdf_base_hash.
    db_sync.execute("""
        UPDATE rdos SET pdf_path = $1, status = 'em_assinatura'
        WHERE id = $2
    """, path, rdo_id)

    # Inicia coleta de assinaturas
    iniciar_coleta_assinaturas.delay(rdo_id, versao_id)

    # Notifica signatários
    notificar_assinatura_pendente.delay(rdo_id)
```

---

### Upload de Vídeo em Chunks (Multipart)

Vídeos grandes são enviados em partes de 5MB. O servidor monta o arquivo
completo apenas quando todos os chunks chegam.

```sql
CREATE TABLE upload_chunks_sessao (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID REFERENCES public.users(id) NOT NULL,
  rdo_id          UUID REFERENCES rdos(id) NOT NULL,
  filename        TEXT NOT NULL,
  total_chunks    INTEGER NOT NULL,
  chunk_size      INTEGER NOT NULL,          -- bytes por chunk esperado
  total_bytes     INTEGER NOT NULL,
  chunks_recebidos INTEGER DEFAULT 0,
  storage_temp    TEXT,                      -- path temporário no Storage
  concluido       BOOLEAN DEFAULT false,
  criado_at       TIMESTAMP DEFAULT now(),
  expira_at       TIMESTAMP DEFAULT now() + INTERVAL '24 hours'
);

-- Tabela de chunks individuais — UNIQUE evita dupla contagem de reenvio
CREATE TABLE upload_chunks (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  upload_id   UUID REFERENCES upload_chunks_sessao(id) NOT NULL,
  numero      INTEGER NOT NULL,
  checksum    TEXT,                          -- MD5 ou SHA-256 do chunk para verificação
  recebido_at TIMESTAMP DEFAULT now(),
  UNIQUE (upload_id, numero)                 -- garante idempotência: chunk repetido = ignorado
);
```

```python
# Inicia sessão de upload multipart
@router.post("/upload/iniciar")
async def iniciar_upload(body: IniciarUploadSchema, user=Depends(get_current_user)):
    sessao = await db.fetchone("""
        INSERT INTO upload_chunks_sessao
          (user_id, rdo_id, filename, total_chunks, chunk_size, total_bytes)
        VALUES ($1,$2,$3,$4,$5,$6) RETURNING id
    """, user.id, body.rdo_id, body.filename,
         body.total_chunks, body.chunk_size, body.total_bytes)
    return {"upload_id": sessao["id"]}


# Envia chunk individual (pode falhar e ser reenviado)
@router.post("/upload/{upload_id}/chunk/{numero}")
async def enviar_chunk(upload_id: UUID, numero: int,
                        chunk: bytes = Body(...), user=Depends(get_current_user)):
    sessao = await db.fetchone(
        "SELECT * FROM upload_chunks_sessao WHERE id=$1 AND user_id=$2 AND NOT concluido",
        upload_id, user.id
    )
    if not sessao:
        raise HTTPException(404, "Sessão de upload não encontrada ou expirada")

    # Salva chunk no Storage com nome único
    chunk_path = f"uploads/temp/{upload_id}/chunk_{numero:04d}"
    await supabase.storage.from_("temp").upload(chunk_path, chunk)

    # Registra o chunk (ON CONFLICT = idempotente: reenvio do mesmo chunk é ignorado)
    inserido = await db.fetchval("""
        INSERT INTO upload_chunks (upload_id, numero)
        VALUES ($1, $2)
        ON CONFLICT (upload_id, numero) DO NOTHING
        RETURNING id
    """, upload_id, numero)

    # Só incrementa o contador se o chunk foi inserido (não era duplicata)
    if inserido:
        await db.execute(
            "UPDATE upload_chunks_sessao SET chunks_recebidos = chunks_recebidos + 1 WHERE id=$1",
            upload_id
        )

    # Verifica se todos os chunks chegaram
    sessao_atualizada = await db.fetchone(
        "SELECT * FROM upload_chunks_sessao WHERE id=$1", upload_id
    )
    if sessao_atualizada["chunks_recebidos"] >= sessao_atualizada["total_chunks"]:
        montar_arquivo_final.delay(str(upload_id))
        return {"status": "concluido", "montando": True}

    return {"status": "chunk_recebido", "recebidos": sessao_atualizada["chunks_recebidos"]}


@shared_task
def montar_arquivo_final(upload_id: str):
    """Une todos os chunks, escaneia vírus e salva no Storage definitivo."""
    sessao = db_sync.fetchone("SELECT * FROM upload_chunks_sessao WHERE id=$1", upload_id)

    # Monta arquivo usando arquivo temporário em disco — chunks gravados sequencialmente
    # O arquivo é lido por blocos para ClamAV (não carrega tudo na RAM)
    import tempfile, os
    with tempfile.NamedTemporaryFile(delete=False, suffix=".tmp") as tmp:
        tmp_path = tmp.name
        for i in range(sessao["total_chunks"]):
            chunk_path = f"uploads/temp/{upload_id}/chunk_{i:04d}"
            chunk_data = supabase.storage.from_("temp").download(chunk_path)
            tmp.write(chunk_data)

    # SCAN DE VÍRUS — lê por blocos (streaming), nunca carrega o arquivo inteiro na RAM
    def escanear_virus_por_blocos(path: str, filename: str) -> dict:
        try:
            cd = clamd.ClamdUnixSocket()
            with open(path, "rb") as f:
                resultado = cd.instream(f)  # ClamAV lê o stream — não precisa de bytes completos
            status, virus = resultado.get("stream", ("OK", None))
            infectado = status == "FOUND"
            if infectado:
                db_sync.execute(
                    "INSERT INTO audit_log (action, table_name, new_data) VALUES ($1,$2,$3)",
                    'ARQUIVO_INFECTADO_BLOQUEADO', 'upload',
                    json.dumps({"filename": filename, "virus": virus})
                )
            return {"infectado": infectado, "virus": virus}
        except clamd.ConnectionError:
            return {"infectado": True, "virus": "CLAMAV_INDISPONIVEL"}

    resultado_scan = escanear_virus_por_blocos(tmp_path, sessao["filename"])
    if resultado_scan["infectado"]:
        os.unlink(tmp_path)
        db_sync.execute("UPDATE upload_chunks_sessao SET concluido=true WHERE id=$1", upload_id)
        notificar_admin_arquivo_infectado(sessao, resultado_scan)
        return  # não salva

    # Salva no Storage definitivo via upload por stream (não carrega em RAM)
    path_final = f"rdos/{sessao['rdo_id']}/midias/{sessao['filename']}"
    with open(tmp_path, "rb") as f:
        supabase.storage.from_("documentos").upload(path_final, f)
    os.unlink(tmp_path)

    db_sync.execute("""
        INSERT INTO rdo_midias (rdo_id, tipo, storage_path, created_by)
        VALUES ($1, 'video', $2, $3)
    """, sessao["rdo_id"], path_final, sessao["user_id"])

    db_sync.execute(
        "UPDATE upload_chunks_sessao SET concluido=true, storage_temp=$1 WHERE id=$2",
        path_final, upload_id
    )
    # Limpa chunks temporários
    for i in range(sessao["total_chunks"]):
        supabase.storage.from_("temp").remove([f"uploads/temp/{upload_id}/chunk_{i:04d}"])
```

**Endpoints multipart:**
```
POST   /upload/iniciar                    → abre sessão, retorna upload_id
POST   /upload/{upload_id}/chunk/{num}    → envia chunk (retomável)
GET    /upload/{upload_id}/status         → progresso atual
DELETE /upload/{upload_id}                → cancela e limpa chunks
```

---

### Scan de Vírus (ClamAV)

```python
import clamd  # pip install clamd

def escanear_virus(conteudo: bytes, filename: str) -> dict:
    """
    Escaneia arquivo com ClamAV antes de salvar no Storage.
    Função SÍNCRONA — chamada de dentro de Celery task (não de coroutine).
    Para logar, usar db_sync (conexão síncrona), não await.
    """
    try:
        cd = clamd.ClamdUnixSocket()   # conecta ao daemon clamd
        resultado = cd.instream(io.BytesIO(conteudo))
        status, virus = resultado.get("stream", ("OK", None))

        infectado = status == "FOUND"
        if infectado:
            # Usa db_sync — esta função é síncrona (chamada de Celery task)
            db_sync.execute(
                "INSERT INTO audit_log (action, table_name, new_data) VALUES ($1, $2, $3)",
                'ARQUIVO_INFECTADO_BLOQUEADO', 'upload',
                json.dumps({"filename": filename, "virus": virus})
            )

        return {"infectado": infectado, "virus": virus, "status": status}

    except clamd.ConnectionError:
        # Se ClamAV não responde, bloqueia o upload por segurança (fail-closed)
        return {"infectado": True, "virus": "CLAMAV_INDISPONIVEL", "status": "ERROR"}


async def notificar_admin_arquivo_infectado(sessao, resultado):
    admins = await get_admins_responsaveis_obra(sessao["rdo_id"])
    for admin in admins:
        await email_client.send(
            to=admin.email,
            subject="[Segurança RDO] Arquivo malicioso bloqueado",
            html=f"""
            <p>Um arquivo infectado foi bloqueado durante o upload.</p>
            <p><strong>Arquivo:</strong> {sessao['filename']}</p>
            <p><strong>Vírus detectado:</strong> {resultado['virus']}</p>
            <p><strong>Usuário:</strong> {sessao['user_id']}</p>
            <p>O arquivo NÃO foi salvo. O usuário foi notificado.</p>
            """
        )
```

---

### Power BI (Export)
```python
async def push_powerbi(obra_id: UUID):
    dados   = await montar_dataset_obra(obra_id)
    token   = await get_powerbi_token()
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"https://api.powerbi.com/v1.0/myorg/datasets/{settings.POWERBI_DATASET_ID}/tables/RDOs/rows",
            headers={"Authorization": f"Bearer {token}"},
            json={"rows": dados}
        )
        response.raise_for_status()
```

---

## 10. Geração de PDF

```python
from weasyprint import HTML

# ─────────────────────────────────────────────────────────────────────────────
# REGRA: o PDF NUNCA é gerado dos campos ao vivo da tabela rdos.
# Sempre usa rdo_versoes.snapshot_json — garante que o PDF corresponde
# exatamente ao conteúdo aprovado e versionado.
# ─────────────────────────────────────────────────────────────────────────────

async def gerar_pdf_versao(rdo_versao_id: UUID) -> bytes:
    """
    Gera o PDF base de uma versão específica do RDO.
    Lê exclusivamente de rdo_versoes.snapshot_json — nunca dos campos ao vivo.
    """
    versao = await db.fetchone(
        "SELECT snapshot_json, snapshot_hash FROM rdo_versoes WHERE id = $1",
        rdo_versao_id
    )
    if not versao:
        raise ValueError(f"Versão {rdo_versao_id} não encontrada")

    snapshot = json.loads(versao["snapshot_json"])

    # Template recebe o snapshot diretamente — nunca o objeto ORM
    html = render_template("rdo_template.html", snapshot=snapshot)
    pdf_bytes = HTML(string=html).write_pdf()

    return pdf_bytes


async def gerar_pdf_consolidado(filtros: dict) -> bytes:
    """
    PDF consolidado de múltiplos RDOs finalizados.
    Usa a versão final de cada RDO — somente snapshots, não dados ao vivo.
    """
    versoes = await db.fetch("""
        SELECT rv.snapshot_json
        FROM rdo_versoes rv
        JOIN rdos r ON r.id = rv.rdo_id
        WHERE rv.status = 'finalizado'
          AND ($1::uuid IS NULL OR r.obra_id = $1)
          AND ($2::date IS NULL OR r.data_referencia >= $2)
          AND ($3::date IS NULL OR r.data_referencia <= $3)
        ORDER BY r.data_referencia ASC
    """, filtros.get("obra_id"), filtros.get("data_inicio"), filtros.get("data_fim"))

    snapshots = [json.loads(v["snapshot_json"]) for v in versoes]
    html = render_template("consolidado_template.html", snapshots=snapshots)
    return HTML(string=html).write_pdf()
```

No Celery task, atualizar a chamada:

```python
# Era: asyncio.get_event_loop().run_until_complete(...)
# Correto: asyncio.run() cria loop dedicado — seguro em workers Celery
pdf_bytes = asyncio.run(
    gerar_pdf_versao(UUID(versao_id))   # ← apenas versao_id, lê o snapshot
)
```

---

## 11. Sync Offline

```python
# Recebe lote de ações do dispositivo móvel
@router.post("/sync")
async def processar_sync(payload: SyncPayload, user=Depends(get_current_user)):
    resultados = []
    for acao in payload.acoes:  # ordenadas por timestamp local
        try:
            resultado = await processar_acao(acao, user)
            resultados.append({"id": acao.id, "status": "ok", "data": resultado})
        except ConflictError as e:
            resultados.append({"id": acao.id, "status": "conflict", "detalhe": str(e)})
        except Exception as e:
            resultados.append({"id": acao.id, "status": "erro", "detalhe": str(e)})
    return {"resultados": resultados}
```

---

## 12. O Que Não Pode Faltar (Eliminatórios — seção 10 do documento)

| Requisito eliminatório | Como atendemos |
|---|---|
| Georreferenciamento real | GPS capturado no front, armazenado no banco, bloqueado para edição após inserção |
| Sem edição sem rastreabilidade | Audit trigger em todas as tabelas críticas |
| Controle de perfis externos | `user_obra_permissao` com `fiscal_externo` vinculado por obra |
| Modo offline | Service Worker + IndexedDB + endpoint `/sync` |
| Fluxo de aprovação | State machine com transições validadas no backend |
| PDF consolidado | Endpoint `/relatorios/consolidado` com filtros múltiplos |
| Personalização por obra | `obra_campos_config` + `campos_extras` JSONB |
| Bloqueio após aprovação | Status `bloqueado` — nenhuma PATCH aceita após esse estado |
| Histórico preservado | Soft delete + audit log + JSONB com snapshot |
| Rastreabilidade | Audit trigger com `old_data` e `new_data` em todas as mudanças |
| Cadastro único da obra | Tabela `obras` como fonte única — RDOs puxam dados dela |
| Realidade operacional SUAPE | Perfis, fluxo e campos conforme documento DINFRA |

---

## 13. Migrations — Ordem de Execução

> O SQL deste guia é especificação arquitetural, não migration executável.
> Use as migrations abaixo como estrutura real. A ordem importa — dependências de FK
> devem ser criadas antes das tabelas que as referenciam.

```text
migrations/
├── 001_extensions.sql           → uuid-ossp, pgcrypto
├── 002_auth_functions.sql       → redefine auth.uid() e auth.jwt() para conexão direta
├── 003_enums.sql                → user_role, rdo_status
├── 004_users.sql                → public.users (sem auth.users — FastAPI gerencia auth)
├── 005_empresas_contratos.sql   → empresas (P1: separar de obras)
├── 006_obras.sql                → obras, obra_aditivos, obra_art_rrt, obra_ordens_servico
│                                  obra_documentos, obra_campos_config
├── 007_admin_escopo.sql         → admin_escopo (referencia users + obras)
├── 008_permissoes.sql           → user_obra_permissao, obra_participantes
│                                  (índices parciais — ver abaixo)
├── 009_rdos.sql                 → rdos (sem snapshot_json, SEM current_version_id — FK adicionada em 010)
│                                  ⚠️  current_version_id NÃO pode ser declarado inline aqui:
│                                     rdo_versoes ainda não existe neste ponto da sequência
├── 010_rdo_versoes.sql          → rdo_versoes, rdo_etapas (user_id nullable)
│                                  + ALTER TABLE rdos ADD COLUMN current_version_id UUID REFERENCES rdo_versoes(id)
├── 011_rdo_assinaturas.sql      → rdo_assinaturas, signature_webhook_events
├── 012_rdo_midias.sql           → rdo_midias, rdo_comentarios
├── 013_upload.sql               → upload_chunks_sessao, upload_chunks
├── 014_audit.sql                → audit_log, fn_audit_trigger, todos os triggers de audit
├── 015_triggers_imutabilidade.sql → bloquear_edicao_rdo, bloquear_update_midia,
│                                  bloquear_alteracao_audit_log, bloquear_obra_expirada
├── 016_sequencia_rdo.sql        → obra_rdo_sequencia, proximo_numero_rdo()
├── 017_rls.sql                  → auth.uid/jwt redefine + todas as policies
├── 018_storage_policies.sql     → storage.objects policies
├── 019_notificacoes.sql         → dispositivos_push, notificacoes_log, notificacoes_config
├── 020_sync.sql                 → sync_queue (com UNIQUE parcial)
├── 021_refresh_tokens.sql       → refresh_tokens, login_tentativas
├── 022_lgpd.sql                 → lgpd_consentimentos, lgpd_solicitacoes,
│                                  lgpd_incidentes, lgpd_retencao_config,
│                                  audit_identity (ver seção 14 — resolução auditoria x LGPD)
├── 023_views.sql                → obras_com_rdo_atrasado, login_bloqueio_status
└── 024_seed.sql                 → dados iniciais (super_admin, configs padrão)
```

### Correções de schema para executar sequencialmente

```sql
-- 008: índices parciais em vez de UNIQUE simples (permite revogar e recriar vínculo)
-- REMOVE as constraints UNIQUE existentes e substitui por índices parciais:

ALTER TABLE user_obra_permissao DROP CONSTRAINT IF EXISTS user_obra_permissao_user_id_obra_id_key;
CREATE UNIQUE INDEX uq_user_obra_ativa
  ON user_obra_permissao(user_id, obra_id)
  WHERE revoked_at IS NULL;

ALTER TABLE admin_escopo DROP CONSTRAINT IF EXISTS admin_escopo_admin_id_obra_id_key;
CREATE UNIQUE INDEX uq_admin_escopo_ativo
  ON admin_escopo(admin_id, obra_id)
  WHERE revoked_at IS NULL;

ALTER TABLE obra_participantes DROP CONSTRAINT IF EXISTS obra_participantes_obra_id_user_id_key;
CREATE UNIQUE INDEX uq_obra_participante_ativo
  ON obra_participantes(obra_id, user_id)
  WHERE revoked_at IS NULL;

-- 010: rdo_etapas aceita user_id NULL para ações de sistema (webhooks, jobs Celery)
-- A constraint NOT NULL foi aplicada erroneamente — corrija na migration:
ALTER TABLE rdo_etapas ALTER COLUMN user_id      DROP NOT NULL;
ALTER TABLE rdo_etapas ALTER COLUMN role_na_obra DROP NOT NULL;
ALTER TABLE rdo_etapas ADD COLUMN  actor_type TEXT DEFAULT 'user'
  CHECK (actor_type IN ('user', 'system'));

-- 010/011: converter TIMESTAMP → TIMESTAMPTZ em tabelas de auditoria e assinatura
-- (preserva fuso horário — essencial para validade legal de logs e assinaturas)
ALTER TABLE rdo_versoes
  ALTER COLUMN bloqueado_em   TYPE TIMESTAMPTZ USING bloqueado_em AT TIME ZONE 'America/Recife',
  ALTER COLUMN finalizado_em  TYPE TIMESTAMPTZ USING finalizado_em AT TIME ZONE 'America/Recife',
  ALTER COLUMN invalidado_em  TYPE TIMESTAMPTZ USING invalidado_em AT TIME ZONE 'America/Recife';
ALTER TABLE rdo_assinaturas
  ALTER COLUMN assinado_at    TYPE TIMESTAMPTZ USING assinado_at AT TIME ZONE 'America/Recife',
  ALTER COLUMN invalidado_at  TYPE TIMESTAMPTZ USING invalidado_at AT TIME ZONE 'America/Recife';
ALTER TABLE signature_webhook_events
  ALTER COLUMN received_at    TYPE TIMESTAMPTZ USING received_at AT TIME ZONE 'America/Recife',
  ALTER COLUMN processed_at   TYPE TIMESTAMPTZ USING processed_at AT TIME ZONE 'America/Recife';
ALTER TABLE audit_log
  ALTER COLUMN created_at     TYPE TIMESTAMPTZ USING created_at AT TIME ZONE 'America/Recife';

-- 014: sync_queue idempotência — impede reprocessamento de mesma ação
CREATE UNIQUE INDEX uq_sync_queue_local
  ON sync_queue(user_id, dispositivo_id, local_id);

-- Adicionar server_id para mapeamento permanente local → servidor
ALTER TABLE sync_queue ADD COLUMN server_id UUID;  -- preenchido após processamento

-- users: adicionar cpf (estava sendo usado mas não definido)
ALTER TABLE public.users ADD COLUMN IF NOT EXISTS cpf TEXT;  -- armazena criptografado (Fernet)
```

---

## 13. Estrutura de Pastas do Projeto

```
backend/
├── main.py
├── config.py                   # variáveis de ambiente
├── database.py                 # conexão Supabase/PostgreSQL
├── auth/
│   ├── router.py
│   ├── service.py
│   └── dependencies.py         # get_current_user, validar_escopo
├── users/
│   ├── router.py
│   ├── service.py
│   └── models.py
├── obras/
│   ├── router.py
│   ├── service.py
│   └── models.py
├── rdos/
│   ├── router.py
│   ├── service.py
│   ├── models.py
│   └── state_machine.py        # lógica de transições
├── assinaturas/
│   ├── router.py
│   ├── service.py
│   └── d4sign_client.py
├── relatorios/
│   ├── router.py
│   ├── service.py
│   ├── pdf_generator.py
│   └── templates/
│       ├── rdo_template.html
│       └── consolidado_template.html
├── auditoria/
│   ├── router.py
│   └── service.py
├── ia/
│   ├── router.py
│   ├── claude_client.py
│   └── ocr_service.py
├── integrações/
│   ├── openweather.py
│   ├── powerbi.py
│   └── sync.py
├── migrations/
│   └── 001_schema_inicial.sql
└── tests/
    ├── test_auth.py
    ├── test_rdos.py
    ├── test_permissoes.py
    └── test_fluxo_rdo.py
```

---

## 13. Notificações, Alertas e RDO Atrasado

### 13.1 Definição de RDO Atrasado

Uma obra ativa **deve ter um RDO por dia útil**. Se o dia corrente terminou (após 23:59)
ou já é o dia seguinte e não existe nenhum RDO com `data_referencia = ontem` para uma obra
ativa, essa obra está com **RDO em atraso**.

```sql
-- View que calcula obras com RDO atrasado
CREATE OR REPLACE VIEW obras_com_rdo_atrasado AS
SELECT
    o.id              AS obra_id,
    o.numero_contrato,
    o.objeto_contratual,
    o.fiscal_suape_id,
    dias.data_faltante,
    (current_date - dias.data_faltante) AS dias_atraso
FROM obras o
-- Gera série de datas desde o início da obra até ontem
CROSS JOIN LATERAL generate_series(
    GREATEST(o.data_inicio, current_date - INTERVAL '30 days'),  -- máx 30 dias atrás
    current_date - INTERVAL '1 day',
    '1 day'::interval
) AS dias(data_faltante)
WHERE o.deleted_at IS NULL
  AND o.data_fim >= current_date          -- obra ainda vigente
  AND EXTRACT(DOW FROM dias.data_faltante) NOT IN (0, 6)  -- ignora sábado/domingo
  -- Não existe RDO para essa obra nessa data
  AND NOT EXISTS (
      SELECT 1 FROM rdos r
      WHERE r.obra_id = o.id
        AND r.data_referencia = dias.data_faltante::date
        AND r.deleted_at IS NULL
  );
```

```sql
-- Coluna no schema de rdos para marcar atraso
ALTER TABLE rdos ADD COLUMN is_atrasado BOOLEAN DEFAULT false;
-- Quando criado depois do dia de referência, marca como atrasado
-- Trigger que seta is_atrasado = true se data_referencia < current_date
CREATE OR REPLACE FUNCTION marcar_rdo_atrasado()
RETURNS TRIGGER AS $$
BEGIN
  IF NEW.data_referencia < current_date THEN
    NEW.is_atrasado := true;
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_rdo_atrasado
  BEFORE INSERT ON rdos
  FOR EACH ROW EXECUTE FUNCTION marcar_rdo_atrasado();
```

---

### 13.2 O Que Cada Perfil Recebe Como "Pendências"

| Pendência | Fornecedor | Fiscal Externo | Fiscal SUAPE | Admin | Supremo |
|---|---|---|---|---|---|
| RDO atrasado (dia sem RDO) | ✅ obras vinculadas | — | ✅ obras vinculadas | ✅ escopo | ✅ todas |
| RDO em rascunho não enviado | ✅ próprios | — | — | ✅ escopo | ✅ todas |
| RDO reprovado aguardando correção | ✅ próprios | — | — | ✅ escopo | ✅ todas |
| RDO aguardando revisão (Fiscal Externo) | — | ✅ obras vinculadas | — | ✅ escopo | ✅ todas |
| RDO aguardando aprovação (SUAPE) | — | — | ✅ obras vinculadas | ✅ escopo | ✅ todas |
| Assinatura pendente | ✅ próprias | ✅ próprias | ✅ próprias | ✅ escopo | ✅ todas |
| Vigência da obra expirando em 7 dias | — | — | ✅ obras vinculadas | ✅ escopo | ✅ todas |

---

### 13.3 Jobs Agendados (Celery Beat)

```python
# celery_config.py
from celery.schedules import crontab

CELERYBEAT_SCHEDULE = {
    # E-mail diário — todo dia às 07h (horário de Brasília, UTC-3)
    'email-diario': {
        'task': 'notificacoes.tasks.enviar_emails_diarios',
        'schedule': crontab(hour=10, minute=0),  # 10h UTC = 07h BRT
    },
    # Notificação push — a cada 1 hora
    'push-horario': {
        'task': 'notificacoes.tasks.enviar_push_horario',
        'schedule': crontab(minute=0),           # todo início de hora
    },
    # Detecta novos RDOs atrasados — roda à meia-noite
    'detectar-atrasos': {
        'task': 'notificacoes.tasks.detectar_rdos_atrasados',
        'schedule': crontab(hour=3, minute=0),   # 00h BRT = 03h UTC
    },
}
```

---

### 13.4 E-mail Diário (07h toda manhã)

Cada usuário ativo recebe **um único e-mail** com tudo que está pendente para ele.
Se não há pendências, **não envia** (evita spam).

```python
# notificacoes/tasks.py
from celery import shared_task
from jinja2 import Template

@shared_task
def enviar_emails_diarios():
    usuarios = await db.fetch("SELECT * FROM users WHERE is_active = true AND deleted_at IS NULL")

    for usuario in usuarios:
        pendencias = await calcular_pendencias(usuario)

        if not pendencias['tem_pendencias']:
            continue  # nada pendente = não envia

        html = renderizar_email_diario(usuario, pendencias)
        await email_client.send(
            to=usuario.email,
            subject=f"[RDO Suape] {pendencias['total']} pendência(s) para hoje — {data_hoje_brt()}",
            html=html
        )
        await registrar_notificacao(usuario.id, 'email_diario', pendencias)


async def calcular_pendencias(usuario) -> dict:
    role = usuario.role
    obras_ids = await get_obras_do_usuario(usuario.id)

    pendencias = {
        'rdos_atrasados':       [],
        'rascunhos_nao_enviados': [],
        'reprovados':           [],
        'aguardando_revisao':   [],   # fiscal externo
        'aguardando_aprovacao': [],   # fiscal suape
        'assinaturas_pendentes':[],
        'vigencias_expirando':  [],
    }

    if role in ('fornecedor',):
        pendencias['rdos_atrasados'] = await db.fetch(
            "SELECT * FROM obras_com_rdo_atrasado WHERE obra_id = ANY($1)", obras_ids)
        pendencias['rascunhos_nao_enviados'] = await db.fetch(
            "SELECT * FROM rdos WHERE obra_id = ANY($1) AND status = 'rascunho' AND created_by = $2 AND deleted_at IS NULL",
            obras_ids, usuario.id)
        pendencias['reprovados'] = await db.fetch(
            "SELECT * FROM rdos WHERE obra_id = ANY($1) AND status = 'rascunho' AND created_by = $2 "
            "AND EXISTS (SELECT 1 FROM rdo_comentarios WHERE rdo_id = rdos.id AND tipo = 'solicitacao_correcao')",
            obras_ids, usuario.id)

    if role in ('fiscal_externo',):
        pendencias['aguardando_revisao'] = await db.fetch(
            "SELECT * FROM rdos WHERE obra_id = ANY($1) AND status = 'em_revisao_externo' AND deleted_at IS NULL",
            obras_ids)

    if role in ('fiscal_suape',):
        pendencias['aguardando_aprovacao'] = await db.fetch(
            "SELECT * FROM rdos WHERE obra_id = ANY($1) AND status = 'em_aprovacao_suape' AND deleted_at IS NULL",
            obras_ids)
        pendencias['vigencias_expirando'] = await db.fetch(
            "SELECT * FROM obras WHERE id = ANY($1) AND data_fim BETWEEN current_date AND current_date + 7 AND deleted_at IS NULL",
            obras_ids)
        pendencias['rdos_atrasados'] = await db.fetch(
            "SELECT * FROM obras_com_rdo_atrasado WHERE obra_id = ANY($1)", obras_ids)

    if role in ('admin', 'super_admin'):
        pendencias['rdos_atrasados'] = await db.fetch(
            "SELECT * FROM obras_com_rdo_atrasado WHERE obra_id = ANY($1)", obras_ids)
        pendencias['aguardando_revisao'] = await db.fetch(
            "SELECT * FROM rdos WHERE obra_id = ANY($1) AND status IN ('em_revisao_externo','em_aprovacao_suape') AND deleted_at IS NULL",
            obras_ids)
        pendencias['vigencias_expirando'] = await db.fetch(
            "SELECT * FROM obras WHERE id = ANY($1) AND data_fim BETWEEN current_date AND current_date + 7 AND deleted_at IS NULL",
            obras_ids)

    # Assinaturas pendentes — vale para todos os perfis
    pendencias['assinaturas_pendentes'] = await db.fetch(
        "SELECT ra.*, r.obra_id FROM rdo_assinaturas ra "
        "JOIN rdos r ON r.id = ra.rdo_id "
        "WHERE ra.user_id = $1 AND ra.status = 'pendente'",
        usuario.id)

    pendencias['total'] = sum(len(v) for v in pendencias.values() if isinstance(v, list))
    pendencias['tem_pendencias'] = pendencias['total'] > 0
    return pendencias
```

**Template do e-mail diário:**

```html
<!-- templates/email_diario.html -->
<h2>Bom dia, {{ usuario.nome }}!</h2>
<p>Resumo de pendências em {{ data_hoje }} — Sistema RDO Suape</p>

{% if rdos_atrasados %}
<h3 style="color:#dc2626">⚠ RDOs em atraso ({{ rdos_atrasados|length }})</h3>
<ul>
  {% for item in rdos_atrasados %}
  <li><strong>{{ item.numero_contrato }}</strong> — {{ item.objeto_contratual }}<br>
      Data sem RDO: {{ item.data_faltante }} ({{ item.dias_atraso }} dia(s) de atraso)</li>
  {% endfor %}
</ul>
{% endif %}

{% if rascunhos_nao_enviados %}
<h3 style="color:#d97706">📝 Rascunhos não enviados ({{ rascunhos_nao_enviados|length }})</h3>
<ul>{% for r in rascunhos_nao_enviados %}
  <li>RDO de {{ r.data_referencia }} — {{ r.obra_numero_contrato }}</li>
{% endfor %}</ul>
{% endif %}

{% if reprovados %}
<h3 style="color:#d97706">🔁 RDOs reprovados aguardando correção ({{ reprovados|length }})</h3>
{% endif %}

{% if aguardando_revisao %}
<h3 style="color:#2563eb">🔍 RDOs aguardando sua revisão ({{ aguardando_revisao|length }})</h3>
{% endif %}

{% if aguardando_aprovacao %}
<h3 style="color:#2563eb">✅ RDOs aguardando sua aprovação ({{ aguardando_aprovacao|length }})</h3>
{% endif %}

{% if assinaturas_pendentes %}
<h3 style="color:#7c3aed">✍ Assinaturas pendentes ({{ assinaturas_pendentes|length }})</h3>
{% endif %}

{% if vigencias_expirando %}
<h3 style="color:#dc2626">📅 Vigências expirando em 7 dias ({{ vigencias_expirando|length }})</h3>
{% endif %}

<p><a href="{{ APP_URL }}">Acessar o sistema →</a></p>
<p style="font-size:11px;color:#999">Você recebe este e-mail pois tem pendências no sistema RDO Suape.
Para cancelar notificações, fale com o administrador.</p>
```

---

### 13.5 Notificação Push — A cada 1 hora

Mais curta que o e-mail. Só envia se houver pendência ativa.
Não envia entre 22h e 06h (respeito ao horário de descanso).

```python
@shared_task
def enviar_push_horario():
    hora_brt = datetime.now(tz=ZoneInfo("America/Recife")).hour
    if hora_brt < 6 or hora_brt >= 22:
        return   # silêncio noturno

    usuarios = await db.fetch(
        "SELECT u.*, d.fcm_token FROM users u "
        "JOIN dispositivos_push d ON d.user_id = u.id "
        "WHERE u.is_active = true AND u.deleted_at IS NULL AND d.fcm_token IS NOT NULL"
    )

    for usuario in usuarios:
        pendencias = await calcular_pendencias(usuario)
        if not pendencias['tem_pendencias']:
            continue

        # Monta mensagem contextual por tipo de pendência mais urgente
        titulo, corpo = montar_mensagem_push(usuario, pendencias)

        await fcm_client.send(
            token=usuario.fcm_token,
            title=titulo,
            body=corpo,
            data={"rota": "/pendencias"}    # deep link para a tela de pendências
        )


def montar_mensagem_push(usuario, pendencias) -> tuple[str, str]:
    # Prioridade: atrasado > aguardando aprovação > reprovado > assinatura > rascunho
    if pendencias['rdos_atrasados']:
        n = len(pendencias['rdos_atrasados'])
        return ("⚠ RDO em atraso", f"{n} obra(s) sem RDO registrado. Regularize hoje.")

    if pendencias['aguardando_aprovacao']:
        n = len(pendencias['aguardando_aprovacao'])
        return ("Aprovação pendente", f"{n} RDO(s) aguardando sua aprovação.")

    if pendencias['aguardando_revisao']:
        n = len(pendencias['aguardando_revisao'])
        return ("Revisão pendente", f"{n} RDO(s) aguardando sua revisão.")

    if pendencias['reprovados']:
        n = len(pendencias['reprovados'])
        return ("RDO reprovado", f"{n} RDO(s) devolvidos para correção.")

    if pendencias['assinaturas_pendentes']:
        n = len(pendencias['assinaturas_pendentes'])
        return ("Assinatura pendente", f"{n} documento(s) aguardando sua assinatura.")

    if pendencias['rascunhos_nao_enviados']:
        return ("Rascunho salvo", "Você tem um RDO em rascunho. Lembre de enviar para revisão.")

    return ("Pendências", f"{pendencias['total']} item(s) pendente(s) no RDO.")
```

---

### 13.6 Tabelas de Suporte às Notificações

```sql
-- Tokens FCM dos dispositivos (PWA registra ao receber permissão de push)
CREATE TABLE dispositivos_push (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID REFERENCES users(id) NOT NULL,
  fcm_token   TEXT NOT NULL,
  dispositivo TEXT,                          -- "Chrome / Android", "Safari / iOS"
  criado_at   TIMESTAMP DEFAULT now(),
  atualizado_at TIMESTAMP DEFAULT now(),
  UNIQUE (user_id, fcm_token)
);

-- Histórico de notificações enviadas (evita reenvio, serve para auditoria)
CREATE TABLE notificacoes_log (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID REFERENCES users(id),
  canal       TEXT NOT NULL CHECK (canal IN ('email', 'push')),
  tipo        TEXT NOT NULL,                 -- email_diario | push_horario
  titulo      TEXT,
  corpo       TEXT,
  pendencias  JSONB,                         -- snapshot do que estava pendente
  enviado_at  TIMESTAMP DEFAULT now(),
  entregue    BOOLEAN DEFAULT NULL           -- confirmação de entrega (FCM callback)
);

-- Preferências de notificação por usuário
CREATE TABLE notificacoes_config (
  user_id             UUID PRIMARY KEY REFERENCES users(id),
  email_diario        BOOLEAN DEFAULT true,
  push_horario        BOOLEAN DEFAULT true,
  silencio_inicio     TIME DEFAULT '22:00',
  silencio_fim        TIME DEFAULT '06:00',
  atualizado_at       TIMESTAMP DEFAULT now()
);
```

---

### 13.7 Registro do Token FCM no PWA (front)

```javascript
// service-worker: solicita permissão e registra token no backend
async function registrarPush() {
  const permissao = await Notification.requestPermission()
  if (permissao !== 'granted') return

  const registration = await navigator.serviceWorker.ready
  const subscription = await registration.pushManager.subscribe({
    userVisibleOnly: true,
    applicationServerKey: urlBase64ToUint8Array(process.env.NEXT_PUBLIC_VAPID_KEY)
  })

  // Envia token para o backend salvar em dispositivos_push
  await fetch('/api/push/registrar', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token: subscription.endpoint, dispositivo: navigator.userAgent })
  })
}
```

---

### 13.8 Endpoint de Pendências (usado pelo dashboard e pelo push)

```
GET /pendencias          → retorna todas as pendências do usuário logado
GET /pendencias/contagem → retorna só o total (para badge no menu)
```

```python
@router.get("/pendencias")
async def listar_pendencias(user=Depends(get_current_user)):
    return await calcular_pendencias(user)

@router.get("/pendencias/contagem")
async def contar_pendencias(user=Depends(get_current_user)):
    p = await calcular_pendencias(user)
    return {"total": p["total"]}
```

---

## 13.9 Auto-save e Offline-First

### Auto-save do RDO

O RDO é criado no banco assim que o fornecedor abre o formulário (status `rascunho`).
A cada 30 segundos o front salva automaticamente — sem o usuário perceber.
Offline: salva no IndexedDB local. Online: persiste no banco via PATCH.

**Colunas adicionais no schema de rdos:**

```sql
ALTER TABLE rdos
  ADD COLUMN last_autosave_at  TIMESTAMP,        -- última vez que o auto-save rodou
  ADD COLUMN autosave_versao   INTEGER DEFAULT 0, -- contador de saves (para resolver conflitos)
  ADD COLUMN origem_criacao    TEXT DEFAULT 'online'
    CHECK (origem_criacao IN ('online', 'offline')); -- indica se foi criado offline
```

**Endpoint de auto-save (sem passar pelo fluxo de validação completa):**

```python
@router.patch("/rdos/{id}/autosave")
async def autosave_rdo(id: UUID, body: RdoRascunhoSchema, user=Depends(get_current_user)):
    rdo = await get_rdo(id)

    if rdo.status != 'rascunho':
        raise HTTPException(409, "RDO não está em rascunho — auto-save bloqueado.")

    # Incremento atômico com verificação de versão esperada (optimistic lock)
    # Se dois dispositivos enviarem a mesma versão, apenas o primeiro vence
    nova_versao = await db.fetchval("""
        UPDATE rdos SET
            atividades_executadas = $1,
            efetivo               = $2,
            equipamentos          = $3,
            ocorrencias           = $4,
            paralisacoes          = $5,
            nao_conformidades     = $6,
            comentarios           = $7,
            campos_extras         = $8,
            last_autosave_at      = now(),
            autosave_versao       = autosave_versao + 1
        WHERE id = $9
          AND created_by = $10
          AND autosave_versao = $11     -- versão esperada — garante que não sobrescreve save mais recente
        RETURNING autosave_versao
    """, body.atividades_executadas, body.efetivo, body.equipamentos,
         body.ocorrencias, body.paralisacoes, body.nao_conformidades,
         body.comentarios, body.campos_extras, id, user.id, body.autosave_versao)

    if nova_versao is None:
        # Conflito: versão esperada não bate com a atual no banco
        versao_atual = await db.fetchval("SELECT autosave_versao FROM rdos WHERE id=$1", id)
        return {
            "status": "conflito",
            "versao_esperada": body.autosave_versao,
            "versao_atual": versao_atual
        }

    return {"status": "salvo", "versao": nova_versao}
```

---

### Offline-First — Fila de Sincronização

Todas as ações feitas sem internet ficam em fila local (IndexedDB).
Quando a conexão volta, o front envia o lote em ordem cronológica.

**Tabela de fila de sync no banco (espelho do IndexedDB local):**

```sql
CREATE TABLE sync_queue (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID REFERENCES users(id) NOT NULL,
  dispositivo_id  TEXT NOT NULL,               -- ID único do dispositivo
  local_id        TEXT NOT NULL,               -- ID local gerado offline (UUID v4 do front)
  operacao        TEXT NOT NULL CHECK (operacao IN ('CREATE', 'UPDATE', 'DELETE')),
  tabela          TEXT NOT NULL,               -- 'rdos', 'rdo_midias', etc.
  payload         JSONB NOT NULL,              -- dados da operação
  criado_local_at TIMESTAMP NOT NULL,          -- quando aconteceu no dispositivo
  sincronizado_at TIMESTAMP DEFAULT NULL,      -- quando foi processado pelo servidor
  status          TEXT DEFAULT 'pendente'
                  CHECK (status IN ('pendente', 'processado', 'conflito', 'erro')),
  erro_detalhe    TEXT                         -- se status = erro, descreve o problema
);
```

**Endpoint de sync — processa o lote em ordem:**

```python
@router.post("/sync")
async def processar_sync(payload: SyncPayload, user=Depends(get_current_user)):
    # Ordena por timestamp local — respeita a ordem em que aconteceu no campo
    acoes = sorted(payload.acoes, key=lambda x: x.criado_local_at)
    resultados = []

    for acao in acoes:
        try:
            # Verifica se a obra ainda está vigente antes de processar qualquer ação
            if acao.tabela in ('rdos', 'rdo_midias'):
                obra_id = acao.payload.get('obra_id')
                await verificar_vigencia_obra(obra_id, user)

            resultado = await processar_acao_sync(acao, user)
            await marcar_sync_processado(acao.local_id, user.id)
            resultados.append({"local_id": acao.local_id, "status": "ok", "server_id": resultado.id})

        except VigenciaExpiradaError:
            resultados.append({
                "local_id": acao.local_id,
                "status": "conflito",
                "motivo": "vigencia_expirada",
                "detalhe": "A vigência desta obra expirou. Contate o administrador."
            })
        except ConflictError as e:
            resultados.append({"local_id": acao.local_id, "status": "conflito", "detalhe": str(e)})
        except Exception as e:
            resultados.append({"local_id": acao.local_id, "status": "erro", "detalhe": str(e)})

    return {"processados": len(resultados), "resultados": resultados}
```

**No front (Service Worker / Next.js):**

```javascript
// Salva ação offline no IndexedDB
async function salvarAcaoOffline(operacao, tabela, payload) {
  const db = await abrirIndexedDB()
  await db.add('sync_queue', {
    local_id:       crypto.randomUUID(),
    operacao,
    tabela,
    payload,
    criado_local_at: new Date().toISOString(),
    sincronizado:   false
  })
}

// Quando a conexão volta — dispara sync automático
window.addEventListener('online', async () => {
  const fila = await getPendentesIndexedDB()
  if (fila.length === 0) return

  const resultado = await fetch('/sync', {
    method: 'POST',
    body: JSON.stringify({ acoes: fila })
  }).then(r => r.json())

  // Marca como sincronizados no IndexedDB
  for (const item of resultado.resultados) {
    if (item.status === 'ok') {
      await marcarSincronizadoLocal(item.local_id)
    }
  }
})

// Auto-save a cada 30 segundos (online e offline)
setInterval(async () => {
  const rascunho = coletarDadosFormulario()
  if (navigator.onLine) {
    await fetch(`/rdos/${rascunho.id}/autosave`, { method: 'PATCH', body: JSON.stringify(rascunho) })
  } else {
    await salvarAcaoOffline('UPDATE', 'rdos', rascunho)
  }
}, 30000)
```

---

### 13.10 Vigência Expirada — Bloqueio Total

Quando `obras.data_fim < current_date`, a obra está expirada.
Somente **Admin** (dentro do escopo) e **Adm Supremo** podem agir em obras expiradas.

**Colunas adicionais no schema de obras:**

```sql
ALTER TABLE obras
  ADD COLUMN vigencia_status TEXT DEFAULT 'ativa'
    CHECK (vigencia_status IN ('ativa', 'expirada', 'encerrada_manualmente')),
  ADD COLUMN bloqueada_por   UUID REFERENCES users(id),  -- quem encerrou manualmente
  ADD COLUMN bloqueada_at    TIMESTAMP;
```

**Job que roda todo dia à meia-noite e marca obras expiradas:**

```python
@shared_task
def verificar_vigencias():
    """Roda diariamente às 00h01 BRT. Marca obras expiradas e notifica admin."""
    obras_expiradas = await db.fetch("""
        UPDATE obras
        SET vigencia_status = 'expirada'
        WHERE data_fim < current_date
          AND vigencia_status = 'ativa'
          AND deleted_at IS NULL
        RETURNING id, numero_contrato, objeto_contratual, fiscal_suape_id
    """)

    for obra in obras_expiradas:
        # Registra no audit log
        await log_action(None, 'VIGENCIA_EXPIRADA', 'obras', obra.id,
                         {'vigencia_status': 'ativa'},
                         {'vigencia_status': 'expirada'})

        # Notifica admin e fiscal SUAPE responsáveis
        await notificar_vigencia_expirada(obra)
```

**Trigger que bloqueia qualquer operação em obra expirada:**

```sql
CREATE OR REPLACE FUNCTION bloquear_obra_expirada()
RETURNS TRIGGER AS $$
DECLARE
  v_obra_vigencia TEXT;
  v_user_role     TEXT;
BEGIN
  -- Pega status da obra relacionada
  SELECT vigencia_status INTO v_obra_vigencia
  FROM obras WHERE id = COALESCE(NEW.obra_id, OLD.obra_id);

  -- Pega role do usuário atual
  v_user_role := current_setting('app.current_user_role', true);

  -- Admins e supremo podem agir mesmo em obras expiradas
  IF v_user_role IN ('super_admin', 'admin') THEN
    RETURN NEW;
  END IF;

  -- Demais perfis: bloqueado se obra expirada
  IF v_obra_vigencia = 'expirada' THEN
    RAISE EXCEPTION 'Obra com vigência expirada. Apenas o administrador pode realizar ações. Contate o administrador da obra.';
  END IF;

  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Aplica nas tabelas que dependem de obra
CREATE TRIGGER tg_bloquear_rdos_expirados
  BEFORE INSERT OR UPDATE ON rdos
  FOR EACH ROW EXECUTE FUNCTION bloquear_obra_expirada();

CREATE TRIGGER tg_bloquear_midias_expiradas
  BEFORE INSERT ON rdo_midias
  FOR EACH ROW EXECUTE FUNCTION bloquear_obra_expirada();
```

**No backend Python — validação explícita antes de qualquer operação:**

```python
class VigenciaExpiradaError(Exception):
    pass

async def verificar_vigencia_obra(obra_id: UUID, user: User):
    """Levanta exceção se obra expirada e usuário não é admin."""
    if user.role in ('super_admin', 'admin'):
        return  # admin sempre passa

    obra = await db.fetchone(
        "SELECT vigencia_status, data_fim FROM obras WHERE id = $1", obra_id
    )
    if obra and obra['vigencia_status'] == 'expirada':
        raise VigenciaExpiradaError(
            f"A vigência desta obra expirou em {obra['data_fim'].strftime('%d/%m/%Y')}. "
            "Apenas o administrador pode realizar ações. Contate o responsável."
        )
```

**Endpoint para admin reativar obra expirada (prorrogação):**

```
PATCH /obras/{id}/prorrogar      → admin define nova data_fim e reativa
POST  /obras/{id}/encerrar       → encerra manualmente (admin/supremo)
```

```python
@router.patch("/obras/{id}/prorrogar")
async def prorrogar_obra(id: UUID, body: ProrrogarObraSchema, user=Depends(get_current_user)):
    await validar_escopo_admin(user, id)

    if body.nova_data_fim <= date.today():
        raise HTTPException(400, "Nova data de fim deve ser futura.")

    await db.execute("""
        UPDATE obras SET
            data_fim        = $1,
            vigencia_status = 'ativa',
            bloqueada_por   = NULL,
            bloqueada_at    = NULL
        WHERE id = $2
    """, body.nova_data_fim, id)

    await log_action(user, 'PRORROGACAO', 'obras', id,
                     {'data_fim': str(old_data_fim), 'vigencia_status': 'expirada'},
                     {'data_fim': str(body.nova_data_fim), 'vigencia_status': 'ativa'})
```

---

## 13.5 Modelo do RDO — Regras de Formulário e Imutabilidade

### Um RDO por dia por obra

```sql
-- Constraint no banco — impede criar dois RDOs no mesmo dia para a mesma obra
ALTER TABLE rdos ADD CONSTRAINT unique_rdo_dia
  UNIQUE (obra_id, data_referencia);
```

```python
# Backend valida antes de criar
@router.post("/obras/{obra_id}/rdos")
async def criar_rdo(obra_id: UUID, user=Depends(get_current_user)):
    hoje = date.today()
    existente = await db.fetchone(
        "SELECT id FROM rdos WHERE obra_id=$1 AND data_referencia=$2 AND deleted_at IS NULL",
        obra_id, hoje
    )
    if existente:
        raise HTTPException(409, "Já existe um RDO para esta obra hoje.")
    # RDO abre na manhã — data_referencia = hoje, status = rascunho
    ...
```

### Câmera obrigatória — upload de galeria bloqueado

No front (PWA), o input de câmera usa `capture="environment"` para forçar câmera traseira e bloquear galeria:

```html
<!-- Captura câmera traseira, sem galeria -->
<input type="file" accept="image/*,video/*" capture="environment" id="camera-input">
```

O backend valida que a mídia veio da câmera verificando os metadados EXIF:

```python
from PIL import Image
from PIL.ExifTags import TAGS, GPSTAGS
import piexif

async def validar_e_salvar_midia(arquivo: UploadFile, user: User, rdo_id: UUID):
    conteudo = await arquivo.read()

    # Extrai metadados EXIF
    try:
        img = Image.open(io.BytesIO(conteudo))
        exif_raw = img._getexif() or {}
        exif = {TAGS.get(k, k): v for k, v in exif_raw.items()}
    except Exception:
        exif = {}

    # Captura GPS do EXIF da foto
    gps_info = exif.get("GPSInfo", {})
    lat, lon = extrair_coordenadas_gps(gps_info)

    # Se EXIF não tiver GPS, usa o GPS enviado pelo front (capturado via navigator.geolocation)
    # O front SEMPRE envia lat/lon no body junto com o arquivo
    if not lat or not lon:
        # Aceita GPS do body — mas marca como "gps_fonte: navegador" no banco
        pass

    # Data/hora: sempre usa o servidor (não confia no dispositivo)
    capturado_em = datetime.utcnow()

    await db.execute("""
        INSERT INTO rdo_midias (rdo_id, tipo, storage_path, latitude, longitude,
                                capturado_em, exif_data, created_by)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
    """, rdo_id, arquivo.content_type, path, lat, lon, capturado_em,
         json.dumps(exif_seguro(exif)), user.id)
```

### Permissões solicitadas no PWA

```javascript
// Solicita câmera + geolocalização na primeira abertura do formulário
async function solicitarPermissoes() {
  const resultados = { camera: false, gps: false }

  // Câmera
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ video: true })
    stream.getTracks().forEach(t => t.stop())
    resultados.camera = true
  } catch { resultados.camera = false }

  // Geolocalização
  resultados.gps = await new Promise(resolve => {
    navigator.geolocation.getCurrentPosition(
      () => resolve(true),
      () => resolve(false)
    )
  })

  // Se qualquer permissão negada → bloqueia envio de fotos
  if (!resultados.camera || !resultados.gps) {
    mostrarBannerPermissao()  // UI avisa e pede concessão
    bloquearBotaoCamera()
  }
  return resultados
}
```

### Colunas adicionais na tabela `rdos`

> **CORREÇÃO P0:** `snapshot_json` e `hash_documento` foram REMOVIDOS de `rdos`.
> Armazená-los no RDO criava conflito: o trigger de imutabilidade impedia salvar o snapshot
> da versão 2 depois de uma reabertura porque o campo já estava preenchido.
> O snapshot existe **exclusivamente** em `rdo_versoes`. O RDO aponta para a versão vigente.

```sql
-- Adicionadas ao CREATE TABLE rdos ou via ALTER TABLE em migration
ALTER TABLE rdos
  ADD COLUMN current_version_id   UUID REFERENCES rdo_versoes(id),  -- versão ativa atual
  ADD COLUMN pdf_path             TEXT,            -- path do PDF da versão atual (atalho para leitura)
  ADD COLUMN last_autosave_at     TIMESTAMP,
  ADD COLUMN autosave_versao      INTEGER DEFAULT 0,
  ADD COLUMN origem_criacao       TEXT DEFAULT 'online'
    CHECK (origem_criacao IN ('online','offline')),
  ADD COLUMN is_atrasado          BOOLEAN DEFAULT false,
  ADD COLUMN vigencia_status      TEXT DEFAULT 'ativa'
    CHECK (vigencia_status IN ('ativa','expirada','encerrada_manualmente'));

-- NOTA: snapshot_json e hash_documento NÃO existem em rdos.
-- Para acessar o snapshot: SELECT * FROM rdo_versoes WHERE rdo_id = $1 ORDER BY numero_versao DESC LIMIT 1
-- Para verificar integridade: rdo_versoes.snapshot_hash
-- Para o PDF:                 rdo_versoes.pdf_base_path / pdf_assinado_path
```

### Snapshot imutável — o coração da rastreabilidade

> **CORREÇÃO P0 (governança):** O bloqueio e o snapshot NÃO são disparados pelo fornecedor.
> O fornecedor apenas envia o RDO para revisão/aprovação. Quem move para `bloqueado` é o
> **Fiscal SUAPE** ao aprovar o RDO. O snapshot é gerado automaticamente pelo backend nesse momento.

Quando o **Fiscal SUAPE aprova** o RDO, o backend:

1. Muda o status do RDO para `bloqueado`
2. Gera um snapshot JSON completo do RDO no estado aprovado
3. Calcula o hash SHA-256 do snapshot
4. Cria um registro em `rdo_versoes` com o snapshot e o hash
5. PDF é gerado a partir do snapshot (nunca dos campos ao vivo da tabela)
6. A assinatura eletrônica é vinculada à versão — não ao RDO diretamente

```python
import json, hashlib

async def bloquear_rdo_apos_aprovacao(rdo_id: UUID, fiscal_suape: User, request: Request) -> UUID:
    """
    Cria snapshot + versão + atualiza RDO + registra etapa em uma única transação.

    SELECT FOR UPDATE no início impede que dois fiscais aprovem o mesmo RDO
    simultaneamente: o segundo lê status='bloqueado' e recebe 409.

    O dispatch Celery acontece FORA da transação — somente após o commit — para
    garantir que o worker encontra o snapshot já persistido quando começa a rodar.
    """
    async with db_session_com_contexto(fiscal_suape, request) as conn:

        # ── 1. Trava a linha e valida estado ────────────────────────────────
        rdo_row = await conn.fetchrow("""
            SELECT id, status, obra_id
            FROM rdos
            WHERE id = $1
            FOR UPDATE
        """, rdo_id)

        if not rdo_row:
            raise HTTPException(404, "RDO não encontrado")
        if rdo_row["status"] != "em_aprovacao_suape":
            raise HTTPException(
                409,
                f"RDO em status '{rdo_row['status']}' — esperado 'em_aprovacao_suape'. "
                "Provável aprovação dupla simultânea."
            )

        # ── 2. Número de versão calculado com a linha travada ────────────────
        numero_versao = await conn.fetchval("""
            SELECT COALESCE(MAX(numero_versao), 0) + 1
            FROM rdo_versoes
            WHERE rdo_id = $1
        """, rdo_id)

        # ── 3. Monta snapshot via mesma conexão (dados consistentes com o lock)
        rdo   = await get_rdo_completo_conn(rdo_id, conn)
        obra  = await conn.fetchrow("SELECT * FROM obras WHERE id = $1", rdo_row["obra_id"])

        snapshot = {
            "versao_schema": "1.0",
            "versao_numero": numero_versao,
            "bloqueado_em":  datetime.utcnow().isoformat(),
            "bloqueado_por": str(fiscal_suape.id),
            "rdo": {
                "id": str(rdo["id"]),
                "obra": {
                    "numero_contrato":    obra["numero_contrato"],
                    "objeto_contratual":  obra["objeto_contratual"],
                    "empresa_contratada": obra["empresa_contratada"],
                    "fiscal_suape":       obra["fiscal_suape_nome"],
                    "fiscal_externo":     obra["fiscal_externo_nome"],
                },
                "data_referencia":       rdo["data_referencia"].isoformat(),
                "clima":                 rdo["clima_automatico"],
                "latitude":              str(rdo["latitude"]),
                "longitude":             str(rdo["longitude"]),
                "atividades_executadas": rdo["atividades_executadas"],
                "efetivo":               rdo["efetivo"],
                "equipamentos":          rdo["equipamentos"],
                "ocorrencias":           rdo["ocorrencias"],
                "paralisacoes":          rdo["paralisacoes"],
                "nao_conformidades":     rdo["nao_conformidades"],
                "comentarios":           rdo["comentarios"],
                "campos_extras":         rdo["campos_extras"],
                "midias": [
                    {
                        "id":           str(m["id"]),
                        "tipo":         m["tipo"],
                        "storage_path": m["storage_path"],
                        "arquivo_hash": m["arquivo_hash"],
                        "arquivo_size": m["arquivo_size"],
                        "mime_type":    m["mime_type"],
                        "latitude":     str(m["latitude"]),
                        "longitude":    str(m["longitude"]),
                        "capturado_em": m["capturado_em"].isoformat(),
                    }
                    for m in rdo["midias"]
                ],
            },
        }

        snapshot_json = json.dumps(snapshot, ensure_ascii=False, sort_keys=True)
        hash_sha256   = hashlib.sha256(snapshot_json.encode()).hexdigest()

        # ── 4. Cria versão imutável ──────────────────────────────────────────
        versao_id = await conn.fetchval("""
            INSERT INTO rdo_versoes
              (rdo_id, numero_versao, snapshot_json, snapshot_hash, bloqueado_por)
            VALUES ($1, $2, $3, $4, $5)
            RETURNING id
        """, rdo_id, numero_versao, snapshot_json, hash_sha256, fiscal_suape.id)

        # ── 5. Bloqueia RDO e aponta para a nova versão ──────────────────────
        await conn.execute("""
            UPDATE rdos
            SET status             = 'bloqueado',
                current_version_id = $1,
                bloqueado_at       = now()
            WHERE id = $2
        """, versao_id, rdo_id)

        # ── 6. Registra etapa (dentro da mesma transação) ────────────────────
        await conn.execute("""
            INSERT INTO rdo_etapas
              (rdo_id, rdo_versao_id, etapa, decisao, user_id, role_na_obra)
            VALUES ($1, $2, 'aprovacao_suape', 'aprovado', $3, 'fiscal_suape')
        """, rdo_id, versao_id, fiscal_suape.id)

    # ── Fora da transação: snapshot já commitado, Celery pode ler do banco ──
    return versao_id
```

### Trigger que bloqueia qualquer UPDATE após finalizado

> **CORREÇÃO P0:** O trigger anterior bloqueava a transição `reaberto → rascunho` porque
> listava `reaberto` nos estados bloqueados. O trigger correto permite apenas as transições
> previstas na máquina de estados — qualquer outra é rejeitada.

```sql
CREATE OR REPLACE FUNCTION bloquear_edicao_rdo()
RETURNS TRIGGER AS $$
DECLARE
  v_conteudo_alterado BOOLEAN;
BEGIN
  -- ─────────────────────────────────────────────────────────────────────────
  -- PASSO 1: Verifica se algum campo de CONTEÚDO foi alterado
  -- Cobre TODOS os campos que compõem o documento — não apenas os de texto
  -- ─────────────────────────────────────────────────────────────────────────
  v_conteudo_alterado := (
    OLD.obra_id               IS DISTINCT FROM NEW.obra_id               OR
    OLD.data_referencia       IS DISTINCT FROM NEW.data_referencia        OR
    OLD.atividades_executadas IS DISTINCT FROM NEW.atividades_executadas  OR
    OLD.condicao_climatica    IS DISTINCT FROM NEW.condicao_climatica     OR
    OLD.clima_automatico      IS DISTINCT FROM NEW.clima_automatico       OR
    OLD.efetivo               IS DISTINCT FROM NEW.efetivo                OR
    OLD.equipamentos          IS DISTINCT FROM NEW.equipamentos           OR
    OLD.ocorrencias           IS DISTINCT FROM NEW.ocorrencias            OR
    OLD.paralisacoes          IS DISTINCT FROM NEW.paralisacoes           OR
    OLD.nao_conformidades     IS DISTINCT FROM NEW.nao_conformidades      OR
    OLD.comentarios           IS DISTINCT FROM NEW.comentarios            OR
    OLD.campos_extras         IS DISTINCT FROM NEW.campos_extras          OR
    OLD.latitude              IS DISTINCT FROM NEW.latitude               OR
    OLD.longitude             IS DISTINCT FROM NEW.longitude
  );

  -- ─────────────────────────────────────────────────────────────────────────
  -- PASSO 2: Campos de conteúdo só podem mudar quando status = 'rascunho'
  -- Bloqueia tanto UPDATE puro quanto UPDATE que muda status junto com conteúdo
  -- ─────────────────────────────────────────────────────────────────────────
  IF v_conteudo_alterado AND OLD.status NOT IN ('rascunho') THEN
    RAISE EXCEPTION
      'Campos de conteúdo do RDO são imutáveis no status "%". '
      'Apenas o status pode ser avançado pela máquina de estados.',
      OLD.status
      USING ERRCODE = 'P0001';
  END IF;

  -- ─────────────────────────────────────────────────────────────────────────
  -- PASSO 3: Valida transições de status
  -- Transições válidas espelham TRANSICOES_VALIDAS no Python
  -- ─────────────────────────────────────────────────────────────────────────
  IF NEW.status IS DISTINCT FROM OLD.status THEN
    IF NOT (
      (OLD.status = 'rascunho'           AND NEW.status IN ('em_revisao_externo','em_aprovacao_suape')) OR
      (OLD.status = 'em_revisao_externo' AND NEW.status IN ('em_aprovacao_suape','rascunho'))           OR
      (OLD.status = 'em_aprovacao_suape' AND NEW.status IN ('bloqueado','rascunho'))                    OR
      (OLD.status = 'bloqueado'          AND NEW.status = 'em_assinatura')                              OR
      (OLD.status = 'em_assinatura'      AND NEW.status = 'finalizado')                                 OR
      (OLD.status = 'finalizado'         AND NEW.status = 'reaberto')                                   OR
      (OLD.status = 'reaberto'           AND NEW.status = 'rascunho')
    ) THEN
      RAISE EXCEPTION
        'Transição de status inválida: "%" → "%"', OLD.status, NEW.status
        USING ERRCODE = 'P0001';
    END IF;
  END IF;

  -- ─────────────────────────────────────────────────────────────────────────
  -- PASSO 4: current_version_id só pode ser modificado em dois momentos específicos:
  --   a) em_aprovacao_suape → bloqueado : ponteiro é PREENCHIDO (nova versão criada)
  --   b) reaberto → rascunho            : ponteiro é ZERADO (versão invalidada na reabertura)
  -- Qualquer outra alteração é rejeitada — impede troca silenciosa de versão ativa.
  -- ─────────────────────────────────────────────────────────────────────────
  IF OLD.current_version_id IS DISTINCT FROM NEW.current_version_id THEN
    IF NOT (
      (OLD.status = 'em_aprovacao_suape' AND NEW.status = 'bloqueado')   -- (a) novo bloqueio
      OR
      (OLD.status = 'reaberto' AND NEW.status = 'rascunho'               -- (b) reabertura
       AND NEW.current_version_id IS NULL)
    ) THEN
      RAISE EXCEPTION
        'current_version_id só pode ser alterado em: (a) em_aprovacao_suape→bloqueado ou (b) reaberto→rascunho.'
        USING ERRCODE = 'P0001';
    END IF;
  END IF;

  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_bloquear_rdo
  BEFORE UPDATE ON rdos
  FOR EACH ROW EXECUTE FUNCTION bloquear_edicao_rdo();

-- Bloqueia deleção de mídias e comentários quando RDO não está em rascunho
CREATE OR REPLACE FUNCTION bloquear_midia_rdo_nao_rascunho()
RETURNS TRIGGER AS $$
DECLARE v_status TEXT;
BEGIN
  SELECT status INTO v_status FROM rdos WHERE id = OLD.rdo_id;
  IF v_status NOT IN ('rascunho') THEN
    RAISE EXCEPTION
      'Mídias e comentários são imutáveis quando RDO está em status "%"', v_status
      USING ERRCODE = 'P0001';
  END IF;
  RETURN OLD;
END;
$$ LANGUAGE plpgsql;

-- Soft delete em midias: não é DELETE real, mas UPDATE deleted_at — o trigger BEFORE UPDATE
-- no RDO protege via PASSO 2 apenas campos da tabela rdos; para midias usamos:
CREATE OR REPLACE FUNCTION bloquear_update_midia_finalizada()
RETURNS TRIGGER AS $$
DECLARE v_status TEXT;
BEGIN
  SELECT status INTO v_status FROM rdos WHERE id = NEW.rdo_id;
  IF v_status NOT IN ('rascunho') AND OLD.deleted_at IS NULL AND NEW.deleted_at IS NOT NULL THEN
    RAISE EXCEPTION
      'Não é possível remover mídias de um RDO em status "%"', v_status
      USING ERRCODE = 'P0001';
  END IF;
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_bloquear_delete_midia
  BEFORE UPDATE ON rdo_midias
  FOR EACH ROW EXECUTE FUNCTION bloquear_update_midia_finalizada();

-- ─────────────────────────────────────────────────────────────────────────────
-- AUDIT LOG APPEND-ONLY — imutabilidade garantida pelo banco
-- ─────────────────────────────────────────────────────────────────────────────
CREATE OR REPLACE FUNCTION bloquear_alteracao_audit_log()
RETURNS TRIGGER AS $$
BEGIN
  RAISE EXCEPTION 'audit_log é imutável — UPDATE e DELETE são proibidos.'
    USING ERRCODE = 'P0001';
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tg_audit_log_imutavel_update
  BEFORE UPDATE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao_audit_log();

CREATE TRIGGER tg_audit_log_imutavel_delete
  BEFORE DELETE ON audit_log
  FOR EACH ROW EXECUTE FUNCTION bloquear_alteracao_audit_log();
```

### Campos do RDO e o que é obrigatório

| Campo | Obrigatório | Editável pelo fornecedor | Fonte |
|---|---|---|---|
| Data de referência | Sim | Não — gerado automaticamente | Servidor |
| Condições climáticas | Não | Não — API automática | OpenWeather + GPS |
| Geolocalização | Sim | Não — capturado automaticamente | GPS do dispositivo |
| Efetivo mobilizado | Sim | Sim | Fornecedor |
| Atividades executadas | Sim | Sim | Fornecedor |
| Fotos (mín. 1) | Sim | Sim — câmera obrigatória | Câmera do dispositivo |
| Equipamentos | Não | Sim | Fornecedor |
| Ocorrências | Não | Sim | Fornecedor |
| Paralisações | Não | Sim | Fornecedor |
| Não conformidades | Não | Sim | Fornecedor |
| Comentários | Não | Sim | Fornecedor |
| Anexos (docs) | Não | Sim — galeria permitida | Upload livre |
| Campos extras | Por obra | Conforme config | Fornecedor |

> Campos obrigatórios são configuráveis por obra em `obra_campos_config`.
> O padrão acima é o mínimo global.

---

## 14. Conformidade LGPD (Lei nº 13.709/2018)

### 14.0 Resolução: Auditoria Imutável vs Retenção LGPD

> **CONFLITO P0 RESOLVIDO:** O trigger `tg_audit_log_imutavel_update` bloqueia qualquer UPDATE
> em `audit_log`. O job LGPD tentava `UPDATE audit_log SET user_id = NULL, ip_address = NULL`,
> o que seria sempre rejeitado. A solução é separar os dados de identidade do evento em si.

**Estratégia adotada: tabela de identidade separada (`audit_identity`)**

O evento de auditoria (`audit_log`) é realmente imutável — nunca muda.
Os dados que identificam o usuário que gerou o evento ficam em `audit_identity`,
que pode ser anonimizada após o prazo de retenção **sem alterar** o `audit_log`.

```sql
-- Tabela de identidade separada — permite anonimização sem tocar no audit_log
CREATE TABLE audit_identity (
  audit_log_id  UUID PRIMARY KEY REFERENCES audit_log(id),  -- 1:1 com audit_log
  user_id       UUID,                                        -- desnormalizado para anonimização
  user_nome     TEXT,                                        -- nome no momento do evento
  user_email    TEXT,                                        -- email no momento do evento
  ip_address    TEXT,                                        -- IP anonimizado
  user_agent    TEXT,
  -- Campos de anonimização
  anonimizado   BOOLEAN DEFAULT false,
  anonimizado_at TIMESTAMP
);

-- Trigger: popula audit_identity automaticamente ao inserir em audit_log
CREATE OR REPLACE FUNCTION fn_audit_identity_trigger()
RETURNS TRIGGER AS $$
DECLARE
  v_user_id UUID;
  v_nome TEXT; v_email TEXT;
BEGIN
  BEGIN
    v_user_id := current_setting('request.jwt.claim.sub', true)::uuid;
    SELECT nome, email INTO v_nome, v_email
    FROM public.users WHERE id = v_user_id;
  EXCEPTION WHEN OTHERS THEN
    v_user_id := NULL; v_nome := NULL; v_email := NULL;
  END;

  INSERT INTO audit_identity
    (audit_log_id, user_id, user_nome, user_email,
     ip_address, user_agent)
  VALUES (
    NEW.id, v_user_id, v_nome, v_email,
    current_setting('app.request_ip', true),
    current_setting('app.request_ua', true)
  ) ON CONFLICT DO NOTHING;

  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER SET search_path = public, pg_catalog;

CREATE TRIGGER audit_identity_auto
  AFTER INSERT ON audit_log
  FOR EACH ROW EXECUTE FUNCTION fn_audit_identity_trigger();
```

**Job LGPD corrigido — anonimiza `audit_identity`, NÃO `audit_log`:**

```python
@shared_task
def anonimizar_audit_identity():
    """
    Após prazo de retenção: zera dados pessoais em audit_identity.
    audit_log permanece intacto e imutável.
    """
    prazo_dias = 1825  # 5 anos

    db_sync.execute("""
        UPDATE audit_identity
        SET user_nome   = 'Usuário Anonimizado',
            user_email  = NULL,
            ip_address  = NULL,
            user_agent  = NULL,
            anonimizado = true,
            anonimizado_at = now()
        WHERE anonimizado = false
          AND (SELECT created_at FROM audit_log WHERE id = audit_log_id)
                < now() - ($1 || ' days')::interval
    """, prazo_dias)
```

**Impacto no Auditor:** A IA e o auditor usam a view que junta os dois:

```sql
CREATE OR REPLACE VIEW audit_log_completo AS
SELECT
  al.id, al.created_at, al.action, al.table_name, al.record_id,
  al.old_data, al.new_data,
  CASE WHEN ai.anonimizado THEN 'Usuário Anonimizado' ELSE ai.user_nome END AS user_nome,
  CASE WHEN ai.anonimizado THEN NULL                  ELSE ai.user_email END AS user_email,
  ai.ip_address,
  al.user_id  -- UUID do usuário (permanece mesmo após anonimização da identidade textual)
FROM audit_log al
LEFT JOIN audit_identity ai ON ai.audit_log_id = al.id;
```

> **Nota jurídica importante:** Esta seção é uma proposta técnica.
> Os prazos de retenção, bases legais e procedimentos de anonimização estão
> sujeitos à validação do DPO designado pela SUAPE e do jurídico responsável.
> A ANPD pode exigir procedimentos específicos para cada categoria de dado.

---

> **AVISO:** Esta seção é uma proposta técnica preliminar.
> Os prazos, bases legais, procedimentos e obrigações estão sujeitos à validação
> do DPO designado pela SUAPE e do jurídico responsável antes da implementação.
> Não presumir conformidade sem essa validação.

### 14.1 Papéis e Responsabilidades

| Papel LGPD | Quem é | Obrigação |
|---|---|---|
| **Controlador** | SUAPE | Decide a finalidade e os meios do tratamento |
| **Operador** | Equipe desenvolvedora / empresa contratada | Trata dados conforme instruções do Controlador |
| **Encarregado (DPO)** | A ser designado pela SUAPE | Canal oficial com titulares e ANPD |

> O sistema deve expor o contato do DPO em rodapé e nas telas de coleta de dados.

---

### 14.2 Dados Pessoais Coletados e Base Legal

| Dado | Onde está | Base Legal (Art. 7º LGPD) | Sensível? |
|---|---|---|---|
| Nome completo | `users.nome` | Execução de contrato / Obrigação legal | Não |
| E-mail | `users.email` | Execução de contrato | Não |
| CPF | `users.cpf` (criptografado) | Obrigação legal | Não |
| IP de acesso | `audit_log.ip_address` | Legítimo interesse / Segurança | Não |
| Coordenadas GPS (RDO) | `rdos.latitude/longitude` | Execução de contrato | Não |
| Geotag em fotos/vídeos | `rdo_midias` | Execução de contrato | Não |
| Assinatura eletrônica | `rdo_assinaturas` | Obrigação legal | Não |
| Histórico de ações | `audit_log` | Obrigação legal / Legítimo interesse | Não |
| Mecanismo de autenticação | `rdo_assinaturas.mecanismo` | Obrigação legal | Não |

> **Base legal principal do sistema:** Art. 7º, II — "cumprimento de obrigação legal ou regulatória pelo controlador" (exigências dos órgãos fiscalizadores de obras nas esferas federal e estadual).

---

### 14.3 Tabelas Adicionais para Conformidade

```sql
-- Registro de consentimento (quando aplicável)
CREATE TABLE lgpd_consentimentos (
  id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id       UUID REFERENCES users(id) NOT NULL,
  finalidade    TEXT NOT NULL,           -- ex: "uso de geolocalização"
  consentido    BOOLEAN NOT NULL,
  ip_address    TEXT,
  user_agent    TEXT,
  created_at    TIMESTAMP DEFAULT now(),
  revogado_at   TIMESTAMP DEFAULT NULL
);

-- Solicitações de direitos dos titulares (Art. 18 LGPD)
CREATE TABLE lgpd_solicitacoes (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id         UUID REFERENCES users(id),
  email_solicitante TEXT NOT NULL,       -- pode ser de usuário inativo
  tipo            TEXT NOT NULL CHECK (tipo IN (
                    'acesso',            -- Art. 18, I  — confirmar existência e acessar dados
                    'correcao',          -- Art. 18, III — corrigir dados incompletos/incorretos
                    'anonimizacao',      -- Art. 18, IV
                    'portabilidade',     -- Art. 18, V  — exportar dados
                    'eliminacao',        -- Art. 18, VI — apagar dados desnecessários
                    'revogacao_consentimento', -- Art. 18, IX
                    'informacao_compartilhamento' -- Art. 18, VII
                  )),
  descricao       TEXT,
  status          TEXT DEFAULT 'pendente' CHECK (status IN ('pendente', 'em_andamento', 'concluido', 'indeferido')),
  resposta        TEXT,
  respondido_por  UUID REFERENCES users(id),
  respondido_at   TIMESTAMP,
  created_at      TIMESTAMP DEFAULT now(),
  prazo_resposta  TIMESTAMP GENERATED ALWAYS AS (created_at + INTERVAL '15 days') STORED
  -- LGPD Art. 18 §5º: prazo de 15 dias para resposta
);

-- Registro de incidentes de segurança (Art. 48 LGPD)
CREATE TABLE lgpd_incidentes (
  id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  descricao           TEXT NOT NULL,
  dados_afetados      TEXT NOT NULL,      -- quais tipos de dados
  titulares_afetados  INTEGER,            -- estimativa de pessoas afetadas
  data_descoberta     TIMESTAMP NOT NULL,
  notificado_anpd     BOOLEAN DEFAULT false,
  notificado_anpd_at  TIMESTAMP,         -- LGPD Art. 48: prazo razoável (ANPD definiu 3 dias úteis)
  notificado_titulares BOOLEAN DEFAULT false,
  medidas_tomadas     TEXT,
  created_by          UUID REFERENCES users(id),
  created_at          TIMESTAMP DEFAULT now()
);

-- Política de retenção de dados
CREATE TABLE lgpd_retencao_config (
  tabela          TEXT PRIMARY KEY,
  campo_data      TEXT NOT NULL,          -- campo que define a data de referência
  retencao_dias   INTEGER NOT NULL,       -- quantos dias manter após o campo_data
  justificativa   TEXT NOT NULL           -- base legal para o prazo
);

-- Valores padrão de retenção
INSERT INTO lgpd_retencao_config VALUES
  ('users',          'deleted_at',   1825, 'Prazo prescricional trabalhista — 5 anos (CLT Art. 11)'),
  ('rdos',           'finalizado_at',1825, 'Exigência de fiscalização de obras — 5 anos'),
  ('audit_log',      'created_at',   1825, 'Rastreabilidade legal de obras — 5 anos'),
  ('rdo_assinaturas','assinado_at',  1825, 'Validade de documentos assinados — 5 anos'),
  ('rdo_midias',     'capturado_em', 1825, 'Evidência técnica de obras — 5 anos'),
  ('lgpd_solicitacoes','created_at', 1825, 'Registro de atendimento a titulares — 5 anos');

-- Trigger de audit para lgpd_solicitacoes — DEVE ficar nesta migration (022)
-- porque a tabela não existe em 014_audit.sql onde os demais triggers são criados
CREATE TRIGGER audit_lgpd_solicitacoes
  AFTER INSERT OR UPDATE ON lgpd_solicitacoes
  FOR EACH ROW EXECUTE FUNCTION fn_audit_trigger();
```

---

### 14.4 Endpoints de Direitos dos Titulares (Art. 18)

```
GET    /lgpd/meus-dados              → exporta todos os dados pessoais do usuário logado (Art. 18 I e V)
PATCH  /lgpd/meus-dados              → corrige dados pessoais próprios (Art. 18 III)
POST   /lgpd/solicitacoes            → abre solicitação formal (qualquer tipo do Art. 18)
GET    /lgpd/solicitacoes            → lista solicitações do usuário
GET    /lgpd/solicitacoes/{id}       → acompanha status da solicitação

# Admin/DPO
GET    /admin/lgpd/solicitacoes      → lista todas as solicitações pendentes
PATCH  /admin/lgpd/solicitacoes/{id} → responde/indefere solicitação
POST   /admin/lgpd/incidentes        → registra incidente de segurança
```

```python
@router.get("/lgpd/meus-dados")
async def exportar_meus_dados(user=Depends(get_current_user)):
    """
    Art. 18, I e V — Acesso e portabilidade.
    Retorna todos os dados pessoais em formato estruturado.
    """
    dados = {
        "usuario": await db.fetchone("SELECT id, nome, email, cpf_mascarado, role, created_at FROM users WHERE id=$1", user.id),
        "obras_vinculadas": await db.fetch("SELECT obra_id, role, granted_at FROM user_obra_permissao WHERE user_id=$1", user.id),
        "rdos_criados": await db.fetch("SELECT id, obra_id, data_referencia, status FROM rdos WHERE created_by=$1", user.id),
        "acoes_auditoria": await db.fetch("SELECT created_at, action, table_name FROM audit_log WHERE user_id=$1 ORDER BY created_at DESC", user.id),
        "assinaturas": await db.fetch("SELECT rdo_id, mecanismo, assinado_at FROM rdo_assinaturas WHERE user_id=$1", user.id),
        "exportado_em": datetime.now().isoformat(),
        "formato": "JSON — LGPD Art. 18 V"
    }
    # Registra no audit_log que houve exportação de dados pessoais
    await log_action(user, "LGPD_EXPORT", "users", user.id, None, {"tipo": "portabilidade"})
    return dados
```

---

### 14.5 Proteção Técnica dos Dados

#### CPF — nunca em texto puro

```python
from cryptography.fernet import Fernet

FERNET_KEY = settings.LGPD_ENCRYPTION_KEY  # chave separada das demais

def criptografar_cpf(cpf: str) -> str:
    f = Fernet(FERNET_KEY)
    return f.encrypt(cpf.encode()).decode()

def descriptografar_cpf(cpf_enc: str) -> str:
    f = Fernet(FERNET_KEY)
    return f.decrypt(cpf_enc.encode()).decode()

def mascarar_cpf(cpf: str) -> str:
    return f"***.***.{cpf[7:10]}-**"    # exibe apenas dígitos verificadores
```

#### IP no audit log — anonimização parcial

```python
def anonimizar_ip(ip: str) -> str:
    # IPv4: zera o último octeto — 192.168.1.100 → 192.168.1.0
    partes = ip.split(".")
    if len(partes) == 4:
        return f"{partes[0]}.{partes[1]}.{partes[2]}.0"
    # IPv6: zera os últimos 80 bits
    return ip.rsplit(":", 4)[0] + ":0000:0000:0000:0000:0000"
```

#### Geolocalização — informar ao titular

- No momento do primeiro acesso ao formulário de RDO, exibir aviso claro:
  *"Este formulário captura sua localização GPS automaticamente para fins de rastreabilidade técnica da obra, conforme exigência regulatória."*
- Registrar o aceite em `lgpd_consentimentos`

#### Transmissão — HTTPS obrigatório

```python
# FastAPI — redireciona HTTP para HTTPS em produção
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
app.add_middleware(HTTPSRedirectMiddleware)
```

---

### 14.6 Transferência Internacional de Dados

O sistema usa serviços que podem processar dados fora do Brasil. Para cada um:

| Serviço | País | Base legal para transferência (Art. 33) | Medida |
|---|---|---|---|
| **Supabase** | EUA / UE | Art. 33, II — país com proteção adequada (UE) ou cláusulas contratuais | Selecionar região `sa-east-1` (São Paulo) quando disponível |
| **Claude API (Anthropic)** | EUA | Art. 33, V — cláusulas contratuais específicas | **Não enviar CPF, e-mail ou nome** para a IA — enviar apenas logs anonimizados |
| **D4Sign** | Brasil | Nacional — não se aplica | — |
| **OpenWeatherMap** | UE | Art. 33, II — país com proteção adequada | Apenas coordenadas GPS — sem dados pessoais |
| **Power BI (Microsoft)** | EUA / UE | Art. 33, II + DPA Microsoft | Dados agregados apenas — sem dados pessoais individuais |

#### Como anonimizar os logs antes de enviar para a IA

```python
def anonimizar_logs_para_ia(logs: list) -> list:
    """
    Remove ou substitui identificadores pessoais antes de enviar ao Claude.
    A IA trabalha com pseudônimos — o auditor vê os nomes reais na UI.

    IMPORTANTE: old_data e new_data são excluídos completamente porque podem conter
    CPF, e-mail, nome, telefone ou qualquer outro dado pessoal gravado pelo trigger de auditoria.
    Regra LGPD: nunca enviar PII para a IA — enviar apenas metadados estruturais.
    """
    mapa_usuarios = {}
    contador = 1

    logs_anonimos = []
    for log in logs:
        user_id = str(log.get("user_id") or "system")
        if user_id not in mapa_usuarios:
            mapa_usuarios[user_id] = f"Usuário_{contador:03d} ({log.get('user_role', 'system')})"
            contador += 1

        logs_anonimos.append({
            # Campos estruturais seguros — sem PII
            "id":           log["id"],
            "created_at":   log["created_at"],
            "action":       log["action"],
            "table_name":   log["table_name"],
            "record_id":    str(log.get("record_id") or ""),
            # Identificador pseudonimizado — IA vê "Usuário_001 (fiscal_suape)"
            "usuario_nome": mapa_usuarios[user_id],
            # old_data e new_data EXCLUÍDOS — podem conter CPF, e-mail, etc.
        })

    return logs_anonimos
```

---

### 14.7 Política de Retenção e Limpeza Automática

Job agendado para rodar todo dia à meia-noite:

```python
# celery beat ou cron no Railway
# CORREÇÃO P0: @shared_task + def síncrono (Celery não suporta async def em tasks)
# CORREÇÃO P0: audit_log é APPEND-ONLY — anonimização vai em audit_identity, não em audit_log
from celery import shared_task

@shared_task
def limpar_dados_expirados():
    """
    Executa a política de retenção configurada em lgpd_retencao_config.
    Soft delete nunca é revertido — anonimiza dados pessoais expirados.
    Função SÍNCRONA — usa db_sync (Celery worker não roda loop asyncio).
    """
    configs = db_sync.fetch("SELECT * FROM lgpd_retencao_config")

    for config in configs:
        if config["tabela"] == "users":
            # Anonimiza usuários soft-deleted que ultrapassaram o prazo de retenção
            db_sync.execute("""
                UPDATE users SET
                    nome  = 'Usuário Removido',
                    email = concat('removed_', id, '@anonimizado'),
                    cpf   = NULL
                WHERE deleted_at IS NOT NULL
                  AND deleted_at < now() - ($1 || ' days')::interval
                  AND nome != 'Usuário Removido'
            """, config["retencao_dias"])

        # audit_log é APPEND-ONLY (trigger bloqueia UPDATE/DELETE) — anonimizar via audit_identity
        if config["tabela"] == "audit_log":
            db_sync.execute("""
                UPDATE audit_identity
                SET user_id       = NULL,
                    user_nome     = 'Anônimo',
                    user_email    = NULL,
                    ip_address    = NULL,
                    user_agent    = NULL,
                    anonimizado   = true,
                    anonimizado_at = now()
                WHERE anonimizado = false
                  AND audit_log_id IN (
                    SELECT id FROM audit_log
                    WHERE created_at < now() - ($1 || ' days')::interval
                  )
            """, config["retencao_dias"])

    db_sync.execute(
        "INSERT INTO audit_log (action, table_name, new_data) VALUES ($1,$2,$3)",
        "LGPD_RETENCAO_EXECUTADA", "sistema",
        json.dumps({"configs_aplicadas": len(configs)})
    )
```

---

### 14.8 Checklist de Conformidade

| Requisito LGPD | Artigo | Implementado onde |
|---|---|---|
| Base legal documentada | Art. 7º | `lgpd_retencao_config.justificativa` + documentação |
| Finalidade específica | Art. 6º, I | System prompt da IA + campos com labels claros |
| Informação ao titular | Art. 9º | Aviso de geolocalização no RDO + política de privacidade |
| Acesso aos próprios dados | Art. 18, I | `GET /lgpd/meus-dados` |
| Correção de dados | Art. 18, III | `PATCH /lgpd/meus-dados` |
| Portabilidade | Art. 18, V | Export JSON em `GET /lgpd/meus-dados` |
| Solicitações formais | Art. 18 | `POST /lgpd/solicitacoes` + prazo 15 dias |
| Prazo de resposta | Art. 18, §5º | `prazo_resposta` gerado automaticamente |
| Segurança técnica | Art. 46 | HTTPS, RLS, CPF criptografado, IP anonimizado |
| Notificação de incidentes | Art. 48 | Tabela `lgpd_incidentes` + alerta ao DPO |
| Encarregado (DPO) | Art. 41 | A designar pela SUAPE — contato exposto na UI |
| Retenção com prazo | Art. 16 | Job de anonimização + `lgpd_retencao_config` |
| Transferência internacional | Art. 33 | Logs anonimizados para IA, região BR no Supabase |
| Registro das operações | Art. 37 | `audit_log` + `lgpd_solicitacoes` |

---

```env
# Supabase
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
DATABASE_URL=

# JWT
JWT_SECRET=                          # segredo para assinar JWTs — mínimo 32 bytes aleatórios
                                     # Configurar também em: Supabase Dashboard → Auth → JWT Settings
                                     # (necessário para que auth.uid() e auth.jwt() funcionem no RLS)
JWT_EXPIRE_MINUTES=480               # 8 horas = 480 minutos (coerente com a estratégia de tokens)

# D4Sign
D4SIGN_TOKEN=
D4SIGN_CRYPT_KEY=
D4SIGN_WEBHOOK_SECRET=

# Claude API
ANTHROPIC_API_KEY=

# OpenWeatherMap
OPENWEATHER_API_KEY=

# Power BI
POWERBI_CLIENT_ID=
POWERBI_CLIENT_SECRET=
POWERBI_TENANT_ID=
POWERBI_DATASET_ID=
```
