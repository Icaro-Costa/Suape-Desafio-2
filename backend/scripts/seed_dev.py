"""
Popula o banco de desenvolvimento com dados realistas: usuarios, obras,
permissoes e RDOs em varios estagios do fluxo (para o front ter o que mostrar
nos graficos de historico/percentual/evidencias).

Uso:
    cd backend && source .venv/bin/activate
    python scripts/seed_dev.py

Idempotente: usa ON CONFLICT DO NOTHING / DO UPDATE, pode rodar mais de uma vez.
"""
import asyncio
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import asyncpg
from passlib.context import CryptContext

from config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto", bcrypt__rounds=12)
SENHA_PADRAO = "suape2026"


async def main():
    conn = await asyncpg.connect(settings.database_service_url or settings.database_url)
    try:
        await seed(conn)
    finally:
        await conn.close()


async def seed(conn: asyncpg.Connection):
    hash_padrao = pwd_context.hash(SENHA_PADRAO)
    hash_admin = pwd_context.hash("admin@suape2026")

    usuarios = [
        ("11111111-1111-1111-1111-111111111111", "Administrador SUAPE", "admin@suape.gov.br", hash_admin, "super_admin"),
        ("22222222-2222-2222-2222-222222222222", "Carlos Mendes", "carlos.admin@suape.gov.br", hash_padrao, "admin"),
        ("33333333-3333-3333-3333-333333333333", "Marina Alves", "marina.alves@suape.gov.br", hash_padrao, "fiscal_suape"),
        ("44444444-4444-4444-4444-444444444444", "Rafael Nogueira", "rafael@fiscaliza.eng.br", hash_padrao, "fiscal_externo"),
        ("55555555-5555-5555-5555-555555555555", "Joao Pereira", "joao@atlanticobras.com", hash_padrao, "fornecedor"),
        ("66666666-6666-6666-6666-666666666666", "Camila Torres", "camila@viaport.com.br", hash_padrao, "fornecedor"),
        ("77777777-7777-7777-7777-777777777777", "Bruno Lima", "bruno@energialitoral.com", hash_padrao, "fornecedor"),
        ("88888888-8888-8888-8888-888888888888", "Helena Costa", "helena@auditoria.gov.br", hash_padrao, "auditor"),
    ]

    for user_id, nome, email, senha_hash, role in usuarios:
        # id=EXCLUDED.id força o id determinístico mesmo se a migration 024 já
        # tiver criado esse e-mail com um uuid aleatório — banco está fresco,
        # então não há FKs ainda apontando para o id antigo.
        await conn.execute(
            """INSERT INTO public.users (id, nome, email, password_hash, role, is_active)
               VALUES ($1,$2,$3,$4,$5,true)
               ON CONFLICT (email) DO UPDATE SET id=EXCLUDED.id, password_hash=$4, is_active=true""",
            user_id, nome, email, senha_hash, role,
        )

    super_admin_id = usuarios[0][0]
    admin_id = usuarios[1][0]
    fiscal_suape_id = usuarios[2][0]
    fiscal_externo_id = usuarios[3][0]
    fornecedor1_id = usuarios[4][0]
    fornecedor2_id = usuarios[5][0]
    fornecedor3_id = usuarios[6][0]

    obras = [
        (
            "aaaaaaaa-0001-0001-0001-000000000001",
            "DINFRA-2026-014",
            "Requalificacao do pier operacional e sistemas de drenagem do complexo portuario",
            "Atlantico Obras e Servicos",
            "Joao Pereira",
            fiscal_suape_id, fiscal_externo_id,
            date(2026, 6, 1), date(2026, 12, 20),
        ),
        (
            "aaaaaaaa-0002-0002-0002-000000000002",
            "DINFRA-2026-021",
            "Manutencao preventiva de vias internas e sinalizacao de seguranca",
            "ViaPort Engenharia",
            "Camila Torres",
            fiscal_suape_id, None,
            date(2026, 5, 12), date(2026, 9, 30),
        ),
        (
            "aaaaaaaa-0003-0003-0003-000000000003",
            "DINFRA-2025-099",
            "Adequacao eletrica de areas administrativas e subestacao auxiliar",
            "Energia Litoral",
            "Bruno Lima",
            fiscal_suape_id, None,
            date(2025, 11, 20), date(2026, 6, 24),
        ),
    ]

    for obra_id, numero, objeto, empresa, responsavel, fsuape, fext, ini, fim in obras:
        await conn.execute(
            """INSERT INTO obras
               (id, numero_contrato, objeto_contratual, empresa_contratada, responsavel_empresa,
                fiscal_suape_id, fiscal_externo_id, data_inicio, data_fim, created_by)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)
               ON CONFLICT (id) DO NOTHING""",
            obra_id, numero, objeto, empresa, responsavel, fsuape, fext, ini, fim, super_admin_id,
        )

    obra1, obra2, obra3 = (o[0] for o in obras)

    # Permissoes por obra
    permissoes = [
        (obra1, fornecedor1_id, "fornecedor"),
        (obra1, fiscal_suape_id, "fiscal_suape"),
        (obra1, fiscal_externo_id, "fiscal_externo"),
        (obra2, fornecedor2_id, "fornecedor"),
        (obra2, fiscal_suape_id, "fiscal_suape"),
        (obra3, fornecedor3_id, "fornecedor"),
        (obra3, fiscal_suape_id, "fiscal_suape"),
    ]
    for obra_id, user_id, role in permissoes:
        await conn.execute(
            """INSERT INTO user_obra_permissao (obra_id, user_id, role, granted_by)
               VALUES ($1,$2,$3,$4)
               ON CONFLICT DO NOTHING""",
            obra_id, user_id, role, super_admin_id,
        )

    # Admin escopado na obra-002 (para exercitar o fluxo de admin com escopo restrito)
    await conn.execute(
        """INSERT INTO admin_escopo (admin_id, obra_id, granted_by)
           VALUES ($1,$2,$3) ON CONFLICT DO NOTHING""",
        admin_id, obra2, super_admin_id,
    )

    # RDOs variados por obra (sequencial + status diferentes para popular os graficos)
    rdos_obra1 = [
        (41, date(2026, 6, 10), "finalizado", "Limpeza e preparo do canteiro, instalacao de tapumes."),
        (43, date(2026, 6, 12), "finalizado", "Escavacao do trecho A e nivelamento de base."),
        (45, date(2026, 6, 15), "finalizado", "Concretagem da fundacao do pier no trecho A."),
        (46, date(2026, 6, 17), "bloqueado", "Compactacao de base e inspecao de drenagem."),
        (47, date(2026, 6, 18), "em_aprovacao_suape", "Concretagem de canaleta lateral e lancamento de formas no trecho B."),
    ]
    rdos_obra2 = [
        (10, date(2026, 6, 1), "finalizado", "Levantamento topografico das vias do setor 3."),
        (14, date(2026, 6, 9), "finalizado", "Fresagem do pavimento no eixo 2."),
        (17, date(2026, 6, 16), "em_revisao_externo", "Aplicacao de base asfaltica no eixo 2."),
        (18, date(2026, 6, 18), "rascunho", "Reposicao de placas e pintura horizontal no eixo 3."),
    ]
    rdos_obra3 = [
        (90, date(2026, 6, 2), "finalizado", "Substituicao de quadros de distribuicao do bloco B."),
        (95, date(2026, 6, 9), "finalizado", "Instalacao de cabeamento da subestacao auxiliar."),
        (98, date(2026, 6, 14), "finalizado", "Testes de isolamento eletrico dos paineis."),
        (100, date(2026, 6, 18), "em_aprovacao_suape", "Reteste eletrico apos correcao da ART."),
    ]

    criados_por = {obra1: fornecedor1_id, obra2: fornecedor2_id, obra3: fornecedor3_id}

    for obra_id, lista in ((obra1, rdos_obra1), (obra2, rdos_obra2), (obra3, rdos_obra3)):
        for numero, data_ref, status, atividades in lista:
            await conn.execute(
                """INSERT INTO rdos
                   (obra_id, numero_sequencial, data_referencia, status, atividades_executadas,
                    condicao_climatica, origem_criacao, created_by)
                   VALUES ($1,$2,$3,$4,$5,'Sol entre nuvens','online',$6)
                   ON CONFLICT (obra_id, data_referencia) DO NOTHING""",
                obra_id, numero, data_ref, status, atividades, criados_por[obra_id],
            )
        await conn.execute(
            """INSERT INTO obra_rdo_sequencia (obra_id, ultimo)
               VALUES ($1, $2)
               ON CONFLICT (obra_id) DO UPDATE SET ultimo = GREATEST(obra_rdo_sequencia.ultimo, $2)""",
            obra_id, max(item[0] for item in lista),
        )

    print("Seed concluido:")
    print(f"  usuarios: {len(usuarios)} (senha padrao: '{SENHA_PADRAO}', exceto admin@suape.gov.br: 'admin@suape2026')")
    print(f"  obras: {len(obras)}")
    print(f"  rdos: {len(rdos_obra1) + len(rdos_obra2) + len(rdos_obra3)}")


if __name__ == "__main__":
    asyncio.run(main())
