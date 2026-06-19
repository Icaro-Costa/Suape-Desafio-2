import { AuditLog, Capacidade, Dashboard, NotificationItem, Obra, Rdo, User } from "./types";

export const demoUser: User = {
  id: "user-super-admin",
  nome: "Administrador SUAPE",
  email: "admin@suape.gov.br",
  role: "super_admin",
  is_active: true
};

export const demoUsers: User[] = [
  demoUser,
  { id: "u-fiscal-suape", nome: "Marina Alves", email: "marina.alves@suape.gov.br", role: "fiscal_suape", is_active: true },
  { id: "u-fiscal-externo", nome: "Rafael Nogueira", email: "rafael@fiscaliza.eng.br", role: "fiscal_externo", is_active: true },
  {
    id: "u-fornecedor",
    nome: "Joao Pereira",
    email: "joao@atlanticobras.com",
    role: "fornecedor",
    is_active: true,
    permissoes_extra: { desativar_usuarios: true }
  },
  { id: "u-auditor", nome: "Helena Costa", email: "helena@auditoria.gov.br", role: "auditor", is_active: false }
];

export const demoCapacidades: Capacidade[] = [
  { chave: "gerenciar_usuarios", label: "Criar e editar usuarios" },
  { chave: "desativar_usuarios", label: "Ativar/desativar/desbloquear usuarios" },
  { chave: "gerenciar_permissoes", label: "Conceder ou revogar permissoes de outros usuarios" },
  { chave: "gerenciar_obras", label: "Criar e editar obras/contratos" },
  { chave: "aprovar_rdo", label: "Aprovar e bloquear RDOs" },
  { chave: "ver_auditoria", label: "Visualizar trilha de auditoria" },
  { chave: "gerar_relatorios", label: "Gerar relatorios e PDFs consolidados" }
];

export const demoObras: Obra[] = [
  {
    id: "obra-001",
    numero_contrato: "DINFRA-2026-014",
    objeto_contratual: "Requalificacao do pier operacional e sistemas de drenagem do complexo portuario",
    empresa_contratada: "Atlantico Obras e Servicos",
    responsavel_empresa: "Joao Pereira",
    fiscal_suape_id: "u-fiscal-suape",
    fiscal_externo_id: "u-fiscal-externo",
    data_inicio: "2026-06-01",
    data_fim: "2026-12-20",
    vigencia_status: "vigente",
    created_at: "2026-06-01T08:00:00",
    legenda: "Requalificacao do pier e drenagem - Atlantico Obras",
    percentual_execucao: 62
  },
  {
    id: "obra-002",
    numero_contrato: "DINFRA-2026-021",
    objeto_contratual: "Manutencao preventiva de vias internas e sinalizacao de seguranca",
    empresa_contratada: "ViaPort Engenharia",
    responsavel_empresa: "Camila Torres",
    fiscal_suape_id: "u-fiscal-suape",
    data_inicio: "2026-05-12",
    data_fim: "2026-09-30",
    vigencia_status: "vigente",
    created_at: "2026-05-12T08:00:00",
    legenda: "Vias internas e sinalizacao - ViaPort Engenharia",
    percentual_execucao: 38
  },
  {
    id: "obra-003",
    numero_contrato: "DINFRA-2025-099",
    objeto_contratual: "Adequacao eletrica de areas administrativas e subestacao auxiliar",
    empresa_contratada: "Energia Litoral",
    responsavel_empresa: "Bruno Lima",
    data_inicio: "2025-11-20",
    data_fim: "2026-06-24",
    vigencia_status: "a vencer",
    created_at: "2025-11-20T08:00:00",
    legenda: "Subestacao auxiliar e areas administrativas - Energia Litoral",
    percentual_execucao: 81
  },
  {
    id: "obra-004",
    numero_contrato: "DINFRA-2024-032",
    objeto_contratual: "Recuperacao emergencial de defensas e pavimentacao em area operacional",
    empresa_contratada: "Porto Forte Construcoes",
    responsavel_empresa: "Luciana Melo",
    fiscal_suape_id: "u-fiscal-suape",
    data_inicio: "2024-03-04",
    data_fim: "2025-02-28",
    vigencia_status: "expirada",
    created_at: "2024-03-04T08:00:00",
    legenda: "Defensas e pavimentacao - Porto Forte",
    percentual_execucao: 94
  },
  {
    id: "obra-005",
    numero_contrato: "DINFRA-2024-087",
    objeto_contratual: "Adequacao de drenagem pluvial em patios administrativos",
    empresa_contratada: "Drenar Nordeste",
    responsavel_empresa: "Andre Carvalho",
    fiscal_suape_id: "u-fiscal-suape",
    data_inicio: "2024-07-15",
    data_fim: "2025-05-30",
    vigencia_status: "encerrada_manualmente",
    created_at: "2024-07-15T08:00:00",
    legenda: "Drenagem dos patios administrativos - Drenar Nordeste",
    percentual_execucao: 100
  }
];

export const demoRdos: Rdo[] = [
  {
    id: "rdo-1041",
    obra_id: "obra-001",
    numero: 41,
    data_referencia: "2026-06-10",
    status: "finalizado",
    atividades_executadas: "Limpeza e preparo do canteiro, instalacao de tapumes.",
    condicao_climatica: "Sol",
    updated_at: "2026-06-10T17:00:00"
  },
  {
    id: "rdo-1043",
    obra_id: "obra-001",
    numero: 43,
    data_referencia: "2026-06-12",
    status: "finalizado",
    atividades_executadas: "Escavacao do trecho A e nivelamento de base.",
    condicao_climatica: "Parcialmente nublado",
    updated_at: "2026-06-12T17:30:00"
  },
  {
    id: "rdo-1045",
    obra_id: "obra-001",
    numero: 45,
    data_referencia: "2026-06-15",
    status: "finalizado",
    atividades_executadas: "Concretagem da fundacao do pier no trecho A.",
    condicao_climatica: "Sol entre nuvens",
    updated_at: "2026-06-15T18:10:00"
  },
  {
    id: "rdo-1046",
    obra_id: "obra-001",
    numero: 46,
    data_referencia: "2026-06-17",
    status: "bloqueado",
    atividades_executadas: "Compactacao de base e inspecao de drenagem.",
    condicao_climatica: "Sol entre nuvens",
    ocorrencias: "Sem ocorrencias impeditivas.",
    latitude: -8.4002,
    longitude: -34.9651,
    autosave_versao: 4,
    updated_at: "2026-06-17T17:35:00"
  },
  {
    id: "rdo-1047",
    obra_id: "obra-001",
    numero: 47,
    data_referencia: "2026-06-18",
    status: "em_aprovacao_suape",
    atividades_executadas: "Concretagem de canaleta lateral, lancamento de formas e verificacao de nivelamento no trecho B.",
    condicao_climatica: "Parcialmente nublado, vento moderado",
    efetivo: [
      { funcao: "Encarregado", quantidade: 1 },
      { funcao: "Pedreiro", quantidade: 8 },
      { funcao: "Servente", quantidade: 12 }
    ],
    equipamentos: [
      { nome: "Retroescavadeira", quantidade: 1, horas: 6 },
      { nome: "Caminhao betoneira", quantidade: 2, horas: 4 }
    ],
    ocorrencias: "Acesso norte liberado parcialmente as 14h20.",
    latitude: -8.3998,
    longitude: -34.9645,
    autosave_versao: 7,
    updated_at: "2026-06-18T15:12:00"
  },
  {
    id: "rdo-210",
    obra_id: "obra-002",
    numero: 10,
    data_referencia: "2026-06-01",
    status: "finalizado",
    atividades_executadas: "Levantamento topografico das vias do setor 3.",
    condicao_climatica: "Sol",
    updated_at: "2026-06-01T17:00:00"
  },
  {
    id: "rdo-214",
    obra_id: "obra-002",
    numero: 14,
    data_referencia: "2026-06-09",
    status: "finalizado",
    atividades_executadas: "Fresagem do pavimento no eixo 2.",
    condicao_climatica: "Nublado",
    updated_at: "2026-06-09T16:40:00"
  },
  {
    id: "rdo-217",
    obra_id: "obra-002",
    numero: 17,
    data_referencia: "2026-06-16",
    status: "em_revisao_externo",
    atividades_executadas: "Aplicacao de base asfaltica no eixo 2.",
    condicao_climatica: "Sol",
    updated_at: "2026-06-16T17:00:00"
  },
  {
    id: "rdo-218",
    obra_id: "obra-002",
    numero: 18,
    data_referencia: "2026-06-18",
    status: "rascunho",
    atividades_executadas: "Reposicao de placas e pintura horizontal no eixo 3.",
    condicao_climatica: "Chuva fraca pela manha",
    ocorrencias: "",
    autosave_versao: 2,
    updated_at: "2026-06-18T13:10:00"
  },
  {
    id: "rdo-090",
    obra_id: "obra-003",
    numero: 90,
    data_referencia: "2026-06-02",
    status: "finalizado",
    atividades_executadas: "Substituicao de quadros de distribuicao do bloco B.",
    condicao_climatica: "Tempo aberto",
    updated_at: "2026-06-02T17:00:00"
  },
  {
    id: "rdo-095",
    obra_id: "obra-003",
    numero: 95,
    data_referencia: "2026-06-09",
    status: "finalizado",
    atividades_executadas: "Instalacao de cabeamento da subestacao auxiliar.",
    condicao_climatica: "Tempo aberto",
    updated_at: "2026-06-09T17:30:00"
  },
  {
    id: "rdo-098",
    obra_id: "obra-003",
    numero: 98,
    data_referencia: "2026-06-14",
    status: "finalizado",
    atividades_executadas: "Testes de isolamento eletrico dos paineis.",
    condicao_climatica: "Tempo aberto",
    updated_at: "2026-06-14T18:00:00"
  },
  {
    id: "rdo-099",
    obra_id: "obra-003",
    numero: 99,
    data_referencia: "2026-06-16",
    status: "reprovado",
    atividades_executadas: "Teste eletrico da subestacao auxiliar.",
    condicao_climatica: "Tempo aberto",
    nao_conformidades: "Faltou anexar ART atualizada.",
    autosave_versao: 5,
    updated_at: "2026-06-16T18:00:00"
  },
  {
    id: "rdo-100",
    obra_id: "obra-003",
    numero: 100,
    data_referencia: "2026-06-18",
    status: "em_aprovacao_suape",
    atividades_executadas: "Reteste eletrico apos correcao da ART.",
    condicao_climatica: "Tempo aberto",
    updated_at: "2026-06-18T18:00:00"
  },
  {
    id: "rdo-432",
    obra_id: "obra-004",
    numero: 32,
    data_referencia: "2025-02-20",
    status: "finalizado",
    atividades_executadas: "Recomposicao final de pavimento e sinalizacao provisoria.",
    condicao_climatica: "Sol",
    updated_at: "2025-02-20T17:20:00"
  },
  {
    id: "rdo-433",
    obra_id: "obra-004",
    numero: 33,
    data_referencia: "2025-02-27",
    status: "em_aprovacao_suape",
    atividades_executadas: "Vistoria final das defensas e conferencia de pendencias.",
    condicao_climatica: "Nublado",
    ocorrencias: "Contrato expirado aguardando regularizacao documental.",
    updated_at: "2025-02-27T16:45:00"
  },
  {
    id: "rdo-871",
    obra_id: "obra-005",
    numero: 71,
    data_referencia: "2025-05-12",
    status: "finalizado",
    atividades_executadas: "Limpeza das canaletas e teste de escoamento.",
    condicao_climatica: "Chuva fraca",
    updated_at: "2025-05-12T17:10:00"
  },
  {
    id: "rdo-872",
    obra_id: "obra-005",
    numero: 72,
    data_referencia: "2025-05-23",
    status: "finalizado",
    atividades_executadas: "Termo de encerramento e retirada do canteiro.",
    condicao_climatica: "Tempo aberto",
    updated_at: "2025-05-23T17:30:00"
  }
];

export const demoDashboard: Dashboard = {
  obras_ativas: 5,
  rdos_pendentes: 7,
  rdos_atrasados: 3,
  sla_medio_horas: 18,
  pendencias_assinatura: 4,
  conformidade_percentual: 92
};

export const demoAuditLogs: AuditLog[] = [
  { id: "log-1", action: "aprovar", table_name: "rdos", user_nome: "Marina Alves", record_id: "rdo-1046", created_at: "2026-06-17T17:35:00" },
  { id: "log-2", action: "update", table_name: "rdo_midias", user_nome: "Joao Pereira", record_id: "midia-881", created_at: "2026-06-18T09:30:00" },
  { id: "log-3", action: "reprovar", table_name: "rdos", user_nome: "Rafael Nogueira", record_id: "rdo-099", created_at: "2026-06-16T18:00:00" }
];

export const demoNotifications: NotificationItem[] = [
  { id: "n-1", titulo: "RDO aguardando SUAPE", mensagem: "Contrato DINFRA-2026-014 possui RDO em aprovacao final.", lida: false, created_at: "2026-06-18T15:20:00" },
  { id: "n-2", titulo: "Assinatura pendente", mensagem: "4 assinaturas juridicas ainda nao foram concluidas.", lida: false, created_at: "2026-06-18T11:00:00" },
  { id: "n-3", titulo: "Prazo de obra", mensagem: "Contrato DINFRA-2025-099 vence em 6 dias.", lida: true, created_at: "2026-06-18T08:00:00" }
];
