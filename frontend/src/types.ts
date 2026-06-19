export type Role =
  | "super_admin"
  | "admin"
  | "gestor"
  | "fiscal_suape"
  | "fiscal_externo"
  | "participante"
  | "fornecedor"
  | "consulta"
  | "auditor";

export type RdoStatus =
  | "rascunho"
  | "em_revisao_externo"
  | "em_aprovacao_suape"
  | "bloqueado"
  | "em_assinatura"
  | "finalizado"
  | "reaberto"
  | "reprovado"
  | "excluido";

export interface User {
  id: string;
  nome: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at?: string;
  // Sobreposicao individual: concede (true) ou revoga (false) uma capacidade
  // independente do cargo. Ausente = usa o padrao do cargo.
  permissoes_extra?: Record<string, boolean>;
}

export interface Capacidade {
  chave: string;
  label: string;
}

export interface Obra {
  id: string;
  numero_contrato: string;
  objeto_contratual: string;
  empresa_contratada: string;
  responsavel_empresa: string;
  fiscal_suape_id?: string | null;
  fiscal_externo_id?: string | null;
  data_inicio?: string | null;
  data_fim?: string | null;
  vigencia_status?: string;
  created_at?: string;
  // Apresentacao no painel de contratos
  foto_capa_url?: string;
  legenda?: string;
  percentual_execucao?: number;
}

export interface Rdo {
  id: string;
  obra_id: string;
  numero?: number;
  data_referencia: string;
  status: RdoStatus;
  atividades_executadas?: string;
  condicao_climatica?: string;
  efetivo?: Array<{ funcao: string; quantidade: number }>;
  equipamentos?: Array<{ nome: string; quantidade: number; horas?: number }>;
  ocorrencias?: string;
  paralisacoes?: string;
  nao_conformidades?: string;
  comentarios?: string;
  latitude?: number;
  longitude?: number;
  autosave_versao?: number;
  updated_at?: string;
}

export interface Dashboard {
  obras_ativas: number;
  rdos_pendentes: number;
  rdos_atrasados: number;
  sla_medio_horas: number;
  pendencias_assinatura: number;
  conformidade_percentual: number;
}

export interface AuditLog {
  id: string;
  action: string;
  table_name: string;
  user_id?: string | null;
  user_nome: string | null;
  user_email?: string | null;
  record_id: string;
  created_at: string;
  old_data?: Record<string, unknown> | null;
  new_data?: Record<string, unknown> | null;
  ip_address?: string | null;
  user_agent?: string | null;
  anonimizado?: boolean;
}

export interface AuditResumo {
  totais: {
    total_eventos: number;
    usuarios_distintos: number;
    exclusoes: number;
    eventos_sistema: number;
  };
  por_acao: Array<{ action: string; total: number }>;
  por_tabela: Array<{ table_name: string; total: number }>;
  top_usuarios: Array<{ user_id: string | null; nome: string; total: number }>;
  por_dia: Array<{ dia: string; total: number }>;
}

export interface NotificationItem {
  id: string;
  titulo: string;
  mensagem: string;
  lida: boolean;
  created_at: string;
}

export interface QueuedOperation {
  local_id: string;
  entidade: "rdo" | "midia" | "comentario";
  operacao: "create" | "update" | "delete";
  payload: unknown;
  dispositivo_id: string;
  timestamp_local: string;
}
