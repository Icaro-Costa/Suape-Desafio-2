import {
  AlertTriangle,
  Archive,
  Ban,
  Bell,
  Bot,
  Building2,
  Camera,
  Check,
  ChevronLeft,
  ChevronRight,
  ClipboardCheck,
  Cloud,
  Download,
  FileCheck2,
  FileClock,
  FileText,
  Gauge,
  History,
  KeyRound,
  ListChecks,
  Loader2,
  Lock,
  LogOut,
  MapPin,
  MessageSquareText,
  PenLine,
  Plus,
  RefreshCcw,
  Search,
  Send,
  ShieldCheck,
  SlidersHorizontal,
  Smartphone,
  Sparkles,
  UploadCloud,
  UserCheck,
  Users,
  Wifi,
  WifiOff,
  X
} from "lucide-react";
import { Dispatch, FormEvent, ReactNode, SetStateAction, useEffect, useMemo, useRef, useState } from "react";
import { api, clearQueue, clearToken, getApiUrl, getDeviceId, getQueue, getToken, queueOperation, setApiUrl, setToken } from "./api";
import { demoAuditLogs, demoCapacidades, demoDashboard, demoNotifications, demoObras, demoRdos, demoUser, demoUsers } from "./mock";
import { AuditLog, AuditResumo, Capacidade, Dashboard, NotificationItem, Obra, Rdo, RdoStatus, Role, User } from "./types";

type SubView = "rdos" | "usuarios" | "relatorios" | "auditoria" | "ia" | "sync";
type View = "home" | "obra" | SubView;
type ObraDraft = {
  numero_contrato: string;
  objeto_contratual: string;
  empresa_contratada: string;
  responsavel_empresa: string;
  data_inicio: string;
  data_fim: string;
};

const emptyObraDraft: ObraDraft = {
  numero_contrato: "",
  objeto_contratual: "",
  empresa_contratada: "",
  responsavel_empresa: "",
  data_inicio: "",
  data_fim: ""
};

const statusLabels: Record<RdoStatus, string> = {
  rascunho: "Rascunho",
  em_revisao_externo: "Fiscal externo",
  em_aprovacao_suape: "Aprovacao SUAPE",
  bloqueado: "Bloqueado",
  em_assinatura: "Assinatura",
  finalizado: "Finalizado",
  reaberto: "Reaberto",
  reprovado: "Reprovado",
  excluido: "Excluido"
};

const vigenciaLabels: Record<string, string> = {
  ativa: "Vigente",
  a_vencer: "A vencer",
  expirada: "Expirada",
  encerrada_manualmente: "Encerrada"
};

function vigenciaLabel(vigencia?: string): string {
  return vigenciaLabels[normalizeVigenciaStatus(vigencia)] || "Vigente";
}

function vigenciaTone(vigencia?: string): "success" | "warning" | "danger" | "neutral" {
  const normalized = normalizeVigenciaStatus(vigencia);
  if (normalized === "expirada") return "danger";
  if (normalized === "encerrada_manualmente") return "neutral";
  if (normalized === "a_vencer") return "warning";
  return "success";
}

function normalizeVigenciaStatus(vigencia?: string): "ativa" | "a_vencer" | "expirada" | "encerrada_manualmente" {
  const normalized = (vigencia || "ativa").toLowerCase().trim().replace(/\s+/g, "_");
  if (normalized === "vigente" || normalized === "ativa" || normalized === "ativo") return "ativa";
  if (normalized === "a_vencer" || normalized === "vence_em_breve") return "a_vencer";
  if (normalized === "encerrada" || normalized === "encerrada_manualmente") return "encerrada_manualmente";
  if (normalized === "expirada" || normalized === "vencida") return "expirada";
  return "ativa";
}

const roleLabels: Record<Role, string> = {
  super_admin: "Master",
  admin: "Admin",
  gestor: "Gestor",
  fiscal_suape: "Fiscal SUAPE",
  fiscal_externo: "Fiscal externo",
  participante: "Participante",
  fornecedor: "Fornecedor",
  consulta: "Consulta",
  auditor: "Auditor"
};

const subViewTitles: Record<SubView, string> = {
  rdos: "RDOs",
  usuarios: "Usuarios",
  relatorios: "Relatorios",
  auditoria: "Auditoria",
  ia: "Assistente IA",
  sync: "Sincronizacao"
};

const funcionalidadesPorPerfil: Record<Role, Array<{ id: SubView; label: string; description: string; icon: ReactNode }>> = {
  super_admin: [
    { id: "rdos", label: "RDOs", description: "Criar, revisar e aprovar relatorios diarios", icon: <FileText size={18} /> },
    { id: "usuarios", label: "Usuarios", description: "Perfis e escopos de acesso", icon: <Users size={18} /> },
    { id: "relatorios", label: "Relatorios", description: "PDFs consolidados e indicadores", icon: <Archive size={18} /> },
    { id: "auditoria", label: "Auditoria", description: "Trilha imutavel de acoes", icon: <History size={18} /> },
    { id: "ia", label: "IA", description: "Assistente tecnico do contrato", icon: <Bot size={18} /> },
    { id: "sync", label: "Offline", description: "Fila de sincronizacao", icon: <Smartphone size={18} /> }
  ],
  admin: [
    { id: "rdos", label: "RDOs", description: "Criar, revisar e aprovar relatorios diarios", icon: <FileText size={18} /> },
    { id: "usuarios", label: "Usuarios", description: "Perfis e escopos de acesso", icon: <Users size={18} /> },
    { id: "relatorios", label: "Relatorios", description: "PDFs consolidados e indicadores", icon: <Archive size={18} /> },
    { id: "auditoria", label: "Auditoria", description: "Trilha imutavel de acoes", icon: <History size={18} /> },
    { id: "ia", label: "IA", description: "Assistente tecnico do contrato", icon: <Bot size={18} /> }
  ],
  gestor: [
    { id: "rdos", label: "RDOs", description: "Acompanhar relatorios diarios", icon: <FileText size={18} /> },
    { id: "relatorios", label: "Relatorios", description: "PDFs consolidados e indicadores", icon: <Archive size={18} /> },
    { id: "ia", label: "IA", description: "Assistente tecnico do contrato", icon: <Bot size={18} /> }
  ],
  fiscal_suape: [
    { id: "rdos", label: "RDOs", description: "Aprovar e bloquear relatorios", icon: <FileText size={18} /> },
    { id: "relatorios", label: "Relatorios", description: "PDFs consolidados e indicadores", icon: <Archive size={18} /> },
    { id: "auditoria", label: "Auditoria", description: "Trilha imutavel de acoes", icon: <History size={18} /> }
  ],
  fiscal_externo: [
    { id: "rdos", label: "RDOs", description: "Revisar relatorios do fornecedor", icon: <FileText size={18} /> },
    { id: "relatorios", label: "Relatorios", description: "PDFs consolidados", icon: <Archive size={18} /> }
  ],
  participante: [{ id: "rdos", label: "RDOs", description: "Acompanhar relatorios diarios", icon: <FileText size={18} /> }],
  fornecedor: [
    { id: "rdos", label: "RDOs", description: "Criar e enviar relatorios diarios", icon: <FileText size={18} /> },
    { id: "sync", label: "Offline", description: "Fila de sincronizacao", icon: <Smartphone size={18} /> }
  ],
  consulta: [{ id: "relatorios", label: "Relatorios", description: "Consultar PDFs e indicadores", icon: <Archive size={18} /> }],
  auditor: [
    { id: "auditoria", label: "Auditoria", description: "Trilha imutavel de acoes", icon: <History size={18} /> },
    { id: "relatorios", label: "Relatorios", description: "PDFs consolidados e indicadores", icon: <Archive size={18} /> }
  ]
};

function formatDate(value?: string | null) {
  if (!value) return "-";
  return new Intl.DateTimeFormat("pt-BR", { day: "2-digit", month: "2-digit", year: "numeric" }).format(parseDateValue(value));
}

function formatDateTime(value?: string) {
  if (!value) return "-";
  return new Intl.DateTimeFormat("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  }).format(new Date(value));
}

function parseDateValue(value: string) {
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const [year, month, day] = value.split("-").map(Number);
    return new Date(year, month - 1, day);
  }
  return new Date(value);
}

function classNames(...items: Array<string | false | null | undefined>) {
  return items.filter(Boolean).join(" ");
}

function BrandMark({ size = 38 }: { size?: number }) {
  return (
    <svg viewBox="0 0 100 100" width={size} height={size} className="brand-mark">
      <g fill="#2E60AD">
        <path d="M50 6 L64 24 L50 34 L36 24 Z" />
        <path d="M50 94 L64 76 L50 66 L36 76 Z" />
        <path d="M6 50 L24 36 L34 50 L24 64 Z" />
        <path d="M94 50 L76 64 L66 50 L76 36 Z" />
        <path d="M24 24 L40 32 L32 40 Z" />
        <path d="M76 24 L60 32 L68 40 Z" />
        <path d="M24 76 L40 68 L32 60 Z" />
        <path d="M76 76 L60 68 L68 60 Z" />
      </g>
      <circle cx="50" cy="50" r="17" fill="#FCB316" />
    </svg>
  );
}

export default function App() {
  const [activeView, setActiveView] = useState<View>("home");
  const previousViewRef = useRef<View>("home");
  const [apiUrlDraft, setApiUrlDraft] = useState(getApiUrl());
  const [isOnline, setIsOnline] = useState(navigator.onLine);
  const [isDemoMode, setIsDemoMode] = useState(!getToken());
  const [loading, setLoading] = useState(false);
  const [user, setUser] = useState<User | null>(getToken() ? null : demoUser);
  const [obras, setObras] = useState<Obra[]>(demoObras);
  const [rdos, setRdos] = useState<Rdo[]>(demoRdos);
  const [users, setUsers] = useState<User[]>(demoUsers);
  const [dashboard, setDashboard] = useState<Dashboard>(demoDashboard);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>(demoAuditLogs);
  const [notifications, setNotifications] = useState<NotificationItem[]>(demoNotifications);
  const [selectedObraId, setSelectedObraId] = useState(demoObras[0]?.id || "");
  const [selectedRdoId, setSelectedRdoId] = useState(demoRdos[0]?.id || "");
  const [toast, setToast] = useState<string | null>(null);
  const [searchTerm, setSearchTerm] = useState("");
  const [statusFilter, setStatusFilter] = useState<"todos" | "ativa" | "a_vencer" | "expirada" | "encerrada_manualmente">("todos");

  useEffect(() => {
    const updateOnline = () => setIsOnline(navigator.onLine);
    window.addEventListener("online", updateOnline);
    window.addEventListener("offline", updateOnline);
    return () => {
      window.removeEventListener("online", updateOnline);
      window.removeEventListener("offline", updateOnline);
    };
  }, []);

  useEffect(() => {
    if (getToken()) {
      void loadFromApi();
    }
  }, []);

  useEffect(() => {
    if (!toast) return;
    const timeoutId = window.setTimeout(() => setToast(null), 10000);
    return () => window.clearTimeout(timeoutId);
  }, [toast]);

  useEffect(() => {
    if (previousViewRef.current !== activeView) {
      setToast(null);
      previousViewRef.current = activeView;
    }
  }, [activeView]);

  async function loadFromApi() {
    setLoading(true);
    try {
      const [me, obrasResponse, dashboardResponse, notificationsResponse] = await Promise.all([
        api.get<User>("/auth/me"),
        api.get<Obra[]>("/obras"),
        api.get<Dashboard>("/ia/dashboard"),
        api.get<NotificationItem[]>("/notificacoes")
      ]);
      setUser(me);
      setObras(obrasResponse);
      setDashboard(dashboardResponse);
      setNotifications(notificationsResponse);
      setSelectedObraId(obrasResponse[0]?.id || "");
      setIsDemoMode(false);

      const rdosPerObra = await Promise.all(
        obrasResponse.map((obra) => api.get<Rdo[]>(`/obras/${obra.id}/rdos`).catch(() => [] as Rdo[]))
      );
      const allRdos = rdosPerObra.flat();
      setRdos(allRdos);
      setSelectedRdoId(allRdos.find((rdo) => rdo.obra_id === obrasResponse[0]?.id)?.id || "");

      if (me.role === "super_admin" || me.role === "admin") {
        setUsers(await api.get<User[]>("/users"));
      }
      if (["super_admin", "admin", "auditor"].includes(me.role)) {
        const logs = await api.get<AuditLog[] | { items?: AuditLog[]; dados?: AuditLog[] }>("/auditoria?por_pagina=20");
        setAuditLogs(Array.isArray(logs) ? logs : logs.dados || logs.items || []);
      }
    } catch {
      setIsDemoMode(true);
      setUser(demoUser);
      setToast("API indisponivel. Interface em modo demonstracao.");
    } finally {
      setLoading(false);
    }
  }

  function handleApiUrlSubmit(event: FormEvent) {
    event.preventDefault();
    setApiUrl(apiUrlDraft);
    setToast("URL da API atualizada.");
    void loadFromApi();
  }

  function handleLogout() {
    clearToken();
    setUser(null);
    setIsDemoMode(true);
  }

  if (!user) {
    return (
      <LoginScreen
        apiUrlDraft={apiUrlDraft}
        isDemoMode={isDemoMode}
        setApiUrlDraft={setApiUrlDraft}
        onApiUrlSubmit={handleApiUrlSubmit}
        onLogin={async (email, password, totpCode) => {
          setLoading(true);
          try {
            const response = await api.post<{ access_token?: string; mfa_required?: boolean }>("/auth/login", {
              email,
              password,
              totp_code: totpCode || undefined
            });
            if (response.mfa_required) {
              setToast("MFA necessario. Informe o codigo TOTP.");
              return;
            }
            if (response.access_token) setToken(response.access_token);
            await loadFromApi();
          } catch {
            setUser(demoUser);
            setIsDemoMode(true);
            setToast("Entrando em modo demonstracao.");
          } finally {
            setLoading(false);
          }
        }}
        loading={loading}
      />
    );
  }

  const selectedObra = obras.find((obra) => obra.id === selectedObraId);
  const visibleRdos = selectedObra ? rdos.filter((rdo) => rdo.obra_id === selectedObra.id) : rdos;
  const selectedRdo = rdos.find((rdo) => rdo.id === selectedRdoId) || visibleRdos[0];
  const queueCount = getQueue().length;

  const funcionalidades = funcionalidadesPorPerfil[user.role] || [];

  function enterObra(obraId: string) {
    setSelectedObraId(obraId);
    setSelectedRdoId(rdos.find((rdo) => rdo.obra_id === obraId)?.id || "");
    setActiveView("obra");
  }

  async function createObra(draft: ObraDraft) {
    const payload = {
      numero_contrato: draft.numero_contrato.trim(),
      objeto_contratual: draft.objeto_contratual.trim(),
      empresa_contratada: draft.empresa_contratada.trim(),
      responsavel_empresa: draft.responsavel_empresa.trim(),
      data_inicio: draft.data_inicio || null,
      data_fim: draft.data_fim || null
    };

    try {
      const created = await api.post<Obra>("/obras", payload);
      setObras((current) => [created, ...current]);
      setSelectedObraId(created.id);
      setActiveView("obra");
      setToast("Contrato criado na API.");
      return created;
    } catch {
      const localObra: Obra = {
        ...payload,
        id: `local-${crypto.randomUUID()}`,
        fiscal_suape_id: null,
        fiscal_externo_id: null,
        vigencia_status: "ativa",
        created_at: new Date().toISOString(),
        legenda: `${payload.objeto_contratual} - ${payload.empresa_contratada}`,
        percentual_execucao: 0
      };
      setObras((current) => [localObra, ...current]);
      setSelectedObraId(localObra.id);
      setActiveView("obra");
      setToast("API indisponivel: contrato criado apenas localmente.");
      return localObra;
    }
  }

  function goBack() {
    if (activeView === "home") return;
    if (activeView === "obra") {
      setActiveView("home");
    } else {
      setActiveView("obra");
    }
  }

  const topTitle = activeView === "home" ? "Meus contratos" : activeView === "obra" ? selectedObra?.numero_contrato || "Contrato" : subViewTitles[activeView as SubView];

  return (
    <div className="app-shell-v2">
      <header className="topbar-v2">
        {activeView === "home" ? (
          <div className="brand">
            <BrandMark />
            <div>
              <strong>RDO Digital</strong>
              <span>Siasp</span>
            </div>
          </div>
        ) : (
          <button className="back-button" onClick={goBack} aria-label="Voltar">
            <ChevronLeft size={20} />
          </button>
        )}
        <div className="topbar-title">
          <h1>{topTitle}</h1>
        </div>
        <div className="topbar-actions">
          <div className={classNames("mode-pill", isDemoMode && "warning")}>{isDemoMode ? "Demo" : "API real"}</div>
          <button className="icon-button" aria-label="Notificacoes" onClick={() => setActiveView("sync")}>
            <Bell size={20} />
            <span className="dot">{notifications.filter((item) => !item.lida).length}</span>
          </button>
          <div className="user-chip">
            <ShieldCheck size={16} />
            <span>{roleLabels[user.role]}</span>
          </div>
          <button className="icon-button" aria-label="Sair" onClick={handleLogout}>
            <LogOut size={19} />
          </button>
        </div>
      </header>

      {toast && (
        <div className="toast" role="status">
          <span>{toast}</span>
          <button onClick={() => setToast(null)} aria-label="Fechar aviso">
            <X size={16} />
          </button>
        </div>
      )}

      <main className="workspace-main">
        {activeView === "home" && (
          <HomeDashboard
            obras={obras}
            rdos={rdos}
            searchTerm={searchTerm}
            setSearchTerm={setSearchTerm}
            statusFilter={statusFilter}
            setStatusFilter={setStatusFilter}
            onEnterObra={enterObra}
            onCreateObra={createObra}
            canCreateObra={user.role === "super_admin" || user.role === "admin"}
          />
        )}

        {activeView === "obra" && selectedObra && (
          <ObraWorkspace
            obra={selectedObra}
            rdosDaObra={visibleRdos}
            funcionalidades={funcionalidades}
            onOpenFuncionalidade={(view) => setActiveView(view)}
          />
        )}

        {activeView === "rdos" && selectedObra && (
          <RdosView
            obras={obras}
            selectedObra={selectedObra}
            selectedRdo={selectedRdo}
            visibleRdos={visibleRdos}
            onSelectObra={enterObra}
            onSelectRdo={setSelectedRdoId}
            onToast={setToast}
            onRdoSaved={(rdo) => {
              setRdos((current) => {
                const exists = current.some((item) => item.id === rdo.id);
                return exists ? current.map((item) => (item.id === rdo.id ? rdo : item)) : [rdo, ...current];
              });
              setSelectedRdoId(rdo.id);
            }}
          />
        )}
        {activeView === "usuarios" && (
          <UsuariosView users={users} obras={obras} currentUser={user} onToast={setToast} onUsersChange={setUsers} />
        )}
        {activeView === "relatorios" && <RelatoriosView obras={obras} selectedObra={selectedObra} onToast={setToast} />}
        {activeView === "auditoria" && <AuditoriaView logs={auditLogs} />}
        {activeView === "ia" && <IaView selectedObra={selectedObra} selectedRdo={selectedRdo} onToast={setToast} />}
        {activeView === "sync" && (
          <SyncView
            apiUrlDraft={apiUrlDraft}
            setApiUrlDraft={setApiUrlDraft}
            onApiUrlSubmit={handleApiUrlSubmit}
            notifications={notifications}
            onToast={setToast}
            reload={loadFromApi}
            loading={loading}
          />
        )}
      </main>

      <div className="sidebar-status-floating" style={{ display: "none" }}>
        <div className={classNames("connection", isOnline ? "online" : "offline")}>
          {isOnline ? <Wifi size={16} /> : <WifiOff size={16} />}
          {isOnline ? "Online" : "Offline"}
        </div>
        <div className="mini-copy">{queueCount} operacoes na fila</div>
      </div>
    </div>
  );
}

function LoginScreen({
  apiUrlDraft,
  setApiUrlDraft,
  onApiUrlSubmit,
  onLogin,
  loading,
  isDemoMode
}: {
  apiUrlDraft: string;
  setApiUrlDraft: (value: string) => void;
  onApiUrlSubmit: (event: FormEvent) => void;
  onLogin: (email: string, password: string, totpCode: string) => Promise<void>;
  loading: boolean;
  isDemoMode: boolean;
}) {
  const [email, setEmail] = useState("admin@suape.gov.br");
  const [password, setPassword] = useState("admin@suape2026");
  const [totpCode, setTotpCode] = useState("");

  return (
    <main className="login-page">
      <section className="login-visual" aria-label="Identidade SUAPE">
        <div className="visual-overlay">
          <p className="eyebrow">Complexo Industrial Portuario</p>
          <h1>Registro diario de obras com evidencias, fluxo e auditoria.</h1>
          <div className="flow-strip">
            <span>Fornecedor</span>
            <ChevronRight size={15} />
            <span>Fiscal externo</span>
            <ChevronRight size={15} />
            <span>SUAPE</span>
            <ChevronRight size={15} />
            <span>Assinaturas</span>
          </div>
        </div>
      </section>
      <section className="login-panel">
        <div className="brand login-brand">
          <BrandMark />
          <div>
            <strong>RDO Digital</strong>
            <span>Siasp</span>
          </div>
        </div>
        <form className="form-grid" onSubmit={(event) => void onApiUrlSubmit(event)}>
          <label>
            API FastAPI
            <input value={apiUrlDraft} onChange={(event) => setApiUrlDraft(event.target.value)} />
          </label>
          <button className="secondary-button" type="submit">
            <RefreshCcw size={16} /> Atualizar
          </button>
        </form>
        <form
          className="login-form"
          onSubmit={(event) => {
            event.preventDefault();
            void onLogin(email, password, totpCode);
          }}
        >
          <label>
            E-mail
            <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" />
          </label>
          <label>
            Senha
            <input value={password} onChange={(event) => setPassword(event.target.value)} type="password" />
          </label>
          <label>
            MFA TOTP
            <input value={totpCode} onChange={(event) => setTotpCode(event.target.value)} placeholder="Opcional" />
          </label>
          <button className="primary-button" type="submit" disabled={loading}>
            {loading ? <Loader2 className="spin" size={17} /> : <KeyRound size={17} />}
            Entrar
          </button>
        </form>
        <div className="login-footnote">
          <ShieldCheck size={16} />
          {isDemoMode ? "Se a API falhar, o painel abre com dados de demonstracao." : "JWT, refresh cookie e MFA seguem o backend existente."}
        </div>
      </section>
    </main>
  );
}

/* ===================== Home: 3 avisos + filtro + cards de contrato ===================== */

function HomeDashboard({
  obras,
  rdos,
  searchTerm,
  setSearchTerm,
  statusFilter,
  setStatusFilter,
  onEnterObra,
  onCreateObra,
  canCreateObra
}: {
  obras: Obra[];
  rdos: Rdo[];
  searchTerm: string;
  setSearchTerm: (value: string) => void;
  statusFilter: "todos" | "ativa" | "a_vencer" | "expirada" | "encerrada_manualmente";
  setStatusFilter: (value: "todos" | "ativa" | "a_vencer" | "expirada" | "encerrada_manualmente") => void;
  onEnterObra: (obraId: string) => void;
  onCreateObra: (draft: ObraDraft) => Promise<Obra>;
  canCreateObra: boolean;
}) {
  const [showCreate, setShowCreate] = useState(false);
  const [creating, setCreating] = useState(false);
  const [novoContrato, setNovoContrato] = useState<ObraDraft>(emptyObraDraft);
  const obrasEmAuditoria = useMemo(
    () => new Set(rdos.filter((rdo) => rdo.status === "em_aprovacao_suape").map((rdo) => rdo.obra_id)),
    [rdos]
  );
  const obrasEmRevisao = useMemo(
    () => new Set(rdos.filter((rdo) => rdo.status === "em_revisao_externo").map((rdo) => rdo.obra_id)),
    [rdos]
  );

  const filteredObras = obras.filter((obra) => {
    const term = searchTerm.trim().toLowerCase();
    const matchesTerm =
      !term ||
      obra.numero_contrato.toLowerCase().includes(term) ||
      obra.empresa_contratada.toLowerCase().includes(term) ||
      obra.objeto_contratual.toLowerCase().includes(term);
    const matchesStatus = statusFilter === "todos" || normalizeVigenciaStatus(obra.vigencia_status) === statusFilter;
    return matchesTerm && matchesStatus;
  });

  async function submitNovoContrato(event: FormEvent) {
    event.preventDefault();
    if (
      !novoContrato.numero_contrato.trim() ||
      !novoContrato.objeto_contratual.trim() ||
      !novoContrato.empresa_contratada.trim() ||
      !novoContrato.responsavel_empresa.trim()
    ) {
      return;
    }

    setCreating(true);
    try {
      await onCreateObra(novoContrato);
      setNovoContrato(emptyObraDraft);
      setShowCreate(false);
    } finally {
      setCreating(false);
    }
  }

  return (
    <div className="home-shell">
      <section className="alert-grid">
        <div className="alert-card tone-contracts">
          <div className="alert-icon">
            <Building2 size={24} />
          </div>
          <div>
            <strong>{obras.length}</strong>
            <span>Contratos que voce participa</span>
          </div>
        </div>
        <div className="alert-card tone-audit">
          <div className="alert-icon">
            <ShieldCheck size={24} />
          </div>
          <div>
            <strong>{obrasEmAuditoria.size}</strong>
            <span>Contratos em auditoria SUAPE</span>
          </div>
        </div>
        <div className="alert-card tone-review">
          <div className="alert-icon">
            <FileClock size={24} />
          </div>
          <div>
            <strong>{obrasEmRevisao.size}</strong>
            <span>Contratos em revisao externa</span>
          </div>
        </div>
      </section>

      <section className="filter-bar">
        <div className="search-box">
          <Search size={17} />
          <input
            placeholder="Buscar por contrato, empresa ou objeto..."
            value={searchTerm}
            onChange={(event) => setSearchTerm(event.target.value)}
          />
        </div>
        <div className="filter-pill-group">
          {(["todos", "ativa", "a_vencer", "expirada", "encerrada_manualmente"] as const).map((option) => (
            <button
              key={option}
              className={classNames("filter-pill", statusFilter === option && "active")}
              onClick={() => setStatusFilter(option)}
            >
              {option === "todos" ? "Todos" : vigenciaLabel(option)}
            </button>
          ))}
        </div>
      </section>

      <section className="page-grid">
        <div className="section-heading contracts-heading">
          <div>
            <h2>Contratos</h2>
            <span>{filteredObras.length} de {obras.length}</span>
          </div>
          {canCreateObra && (
            <button className="primary-button compact-button" onClick={() => setShowCreate((value) => !value)}>
              <Plus size={16} /> Novo contrato
            </button>
          )}
        </div>
        {showCreate && (
          <form className="inline-form-card contract-create-form" onSubmit={submitNovoContrato}>
            <div className="form-grid two-col">
              <label>
                Numero do contrato
                <input
                  value={novoContrato.numero_contrato}
                  onChange={(event) => setNovoContrato({ ...novoContrato, numero_contrato: event.target.value })}
                  placeholder="DINFRA-2026-000"
                  required
                />
              </label>
              <label>
                Empresa contratada
                <input
                  value={novoContrato.empresa_contratada}
                  onChange={(event) => setNovoContrato({ ...novoContrato, empresa_contratada: event.target.value })}
                  required
                />
              </label>
              <label>
                Responsavel da empresa
                <input
                  value={novoContrato.responsavel_empresa}
                  onChange={(event) => setNovoContrato({ ...novoContrato, responsavel_empresa: event.target.value })}
                  required
                />
              </label>
              <label>
                Inicio
                <input
                  type="date"
                  value={novoContrato.data_inicio}
                  onChange={(event) => setNovoContrato({ ...novoContrato, data_inicio: event.target.value })}
                />
              </label>
              <label>
                Termino previsto
                <input
                  type="date"
                  value={novoContrato.data_fim}
                  onChange={(event) => setNovoContrato({ ...novoContrato, data_fim: event.target.value })}
                />
              </label>
              <label className="full-row">
                Objeto contratual
                <textarea
                  value={novoContrato.objeto_contratual}
                  onChange={(event) => setNovoContrato({ ...novoContrato, objeto_contratual: event.target.value })}
                  rows={3}
                  required
                />
              </label>
            </div>
            <div className="actions-bar">
              <button className="primary-button" type="submit" disabled={creating}>
                {creating ? <Loader2 className="spin" size={16} /> : <Check size={16} />} Criar contrato
              </button>
              <button className="secondary-button" type="button" onClick={() => setShowCreate(false)}>
                <X size={16} /> Cancelar
              </button>
            </div>
          </form>
        )}
        <div className="contract-grid">
          {filteredObras.map((obra) => {
            const obraRdos = rdos.filter((rdo) => rdo.obra_id === obra.id);
            const pendentes = obraRdos.filter((rdo) => !["finalizado", "excluido"].includes(rdo.status)).length;
            return (
              <button key={obra.id} className="contract-card" onClick={() => onEnterObra(obra.id)}>
                <div
                  className="contract-cover"
                  style={obra.foto_capa_url ? { backgroundImage: `url(${obra.foto_capa_url})` } : undefined}
                >
                  <BrandMark size={28} />
                  <span className="contract-cover-tag">{obra.numero_contrato}</span>
                </div>
                <div className="contract-body">
                  <h3>{obra.empresa_contratada}</h3>
                  <p>{obra.legenda || obra.objeto_contratual}</p>
                  <div className="contract-meta-row">
                    <StatusBadge
                      label={vigenciaLabel(obra.vigencia_status)}
                      tone={vigenciaTone(obra.vigencia_status)}
                    />
                    <small>{pendentes} RDO(s) em andamento</small>
                  </div>
                </div>
              </button>
            );
          })}
          {filteredObras.length === 0 && <EmptyState title="Nenhum contrato encontrado com este filtro" />}
        </div>
      </section>
    </div>
  );
}

/* ===================== Workspace do contrato: funcionalidades + historico ===================== */

function ObraWorkspace({
  obra,
  rdosDaObra,
  funcionalidades,
  onOpenFuncionalidade
}: {
  obra: Obra;
  rdosDaObra: Rdo[];
  funcionalidades: Array<{ id: SubView; label: string; description: string; icon: ReactNode }>;
  onOpenFuncionalidade: (view: SubView) => void;
}) {
  return (
    <div className="obra-workspace">
      <section className="obra-hero">
        <div className="obra-hero-info">
          <p className="eyebrow">{obra.numero_contrato}</p>
          <h2>{obra.empresa_contratada}</h2>
          <p>{obra.objeto_contratual}</p>
        </div>
        <div className="obra-hero-badges">
          <StatusBadge
            label={vigenciaLabel(obra.vigencia_status)}
            tone={vigenciaTone(obra.vigencia_status)}
          />
        </div>
      </section>

      <section className="page-grid">
        <div className="section-heading">
          <h2>Funcionalidades disponiveis</h2>
        </div>
        <div className="func-grid">
          {funcionalidades.map((item) => (
            <button key={item.id} className="func-card" onClick={() => onOpenFuncionalidade(item.id)}>
              <div className="func-card-icon">{item.icon}</div>
              <strong>{item.label}</strong>
              <small>{item.description}</small>
            </button>
          ))}
        </div>
      </section>

      <section className="charts-row">
        <RdoHistoryChart rdos={rdosDaObra} />
        <ProgressDonut obra={obra} rdos={rdosDaObra} />
      </section>

      <section className="chart-panel">
        <h3>Evidencias do avanco fisico</h3>
        <p className="panel-sub">Fotos registradas nos RDOs aprovados, em ordem cronologica</p>
        <PhotoTimeline rdos={rdosDaObra} />
      </section>
    </div>
  );
}

function RdoHistoryChart({ rdos }: { rdos: Rdo[] }) {
  const ordenados = [...rdos].sort((a, b) => a.data_referencia.localeCompare(b.data_referencia));
  const finalizados = ordenados.filter((rdo) => rdo.status === "finalizado");
  const emAndamento = ordenados.filter((rdo) => !["finalizado", "excluido", "reprovado"].includes(rdo.status));
  const maxBars = ordenados.slice(-10);
  const maxNumero = Math.max(1, ...maxBars.map(() => 1));

  return (
    <div className="chart-panel">
      <h3>Historico do contrato</h3>
      <p className="panel-sub">RDOs aprovados ao longo do tempo</p>
      {emAndamento.length > 0 && (
        <span className="pending-pill">
          <FileClock size={14} /> +{emAndamento.length} RDO em processamento
        </span>
      )}
      {maxBars.length === 0 ? (
        <div className="empty-inline">Nenhum RDO registrado ainda</div>
      ) : (
        <div className="rdo-history-bars">
          {maxBars.map((rdo) => {
            const isFinal = rdo.status === "finalizado";
            const height = isFinal ? 100 : rdo.status === "rascunho" ? 30 : 65;
            return (
              <div className="rdo-history-bar-wrap" key={rdo.id}>
                <div
                  className={classNames("rdo-history-bar", isFinal && "finalizado")}
                  style={{ height: `${(height / maxNumero) * 1}%` }}
                  title={`RDO ${rdo.numero || ""} - ${statusLabels[rdo.status]}`}
                />
                <small>{formatDate(rdo.data_referencia).slice(0, 5)}</small>
              </div>
            );
          })}
        </div>
      )}
      <div className="rdo-history-legend">
        <span className="legend-dot">
          <span style={{ background: "var(--green)" }} /> Aprovados ({finalizados.length})
        </span>
        <span className="legend-dot">
          <span style={{ background: "var(--blue)" }} /> Em fluxo ({emAndamento.length})
        </span>
      </div>
    </div>
  );
}

function ProgressDonut({ obra, rdos }: { obra: Obra; rdos: Rdo[] }) {
  const total = rdos.length;
  const finalizados = rdos.filter((rdo) => rdo.status === "finalizado").length;
  const computado = total > 0 ? Math.round((finalizados / total) * 100) : 0;
  const percentual = obra.percentual_execucao ?? computado;
  const radius = 52;
  const circumference = 2 * Math.PI * radius;
  const dash = (percentual / 100) * circumference;

  return (
    <div className="chart-panel">
      <h3>Percentual de execucao</h3>
      <p className="panel-sub">Avanco fisico estimado da obra</p>
      <div className="donut-wrap">
        <div className="donut-figure">
          <svg viewBox="0 0 130 130">
            <circle cx="65" cy="65" r={radius} fill="none" stroke="var(--line)" strokeWidth="14" />
            <circle
              cx="65"
              cy="65"
              r={radius}
              fill="none"
              stroke="var(--gold)"
              strokeWidth="14"
              strokeDasharray={`${dash} ${circumference - dash}`}
              strokeLinecap="round"
            />
          </svg>
          <div className="donut-center">
            <strong>{percentual}%</strong>
            <small>concluido</small>
          </div>
        </div>
        <div className="donut-stats">
          <div className="donut-stat">
            <Check size={15} color="var(--green)" /> <strong>{finalizados}</strong> RDOs finalizados
          </div>
          <div className="donut-stat">
            <FileClock size={15} color="var(--blue)" /> <strong>{total - finalizados}</strong> em andamento
          </div>
          <div className="donut-stat donut-stat-deadline">
            <div>
              <Calendar18 /> <strong>{formatDate(obra.data_fim)}</strong> termino previsto
            </div>
            <small className={classNames("deadline-days", diasRestantes(obra.data_fim) !== null && diasRestantes(obra.data_fim)! < 0 && "overdue")}>
              {formatDiasRestantes(obra.data_fim)}
            </small>
          </div>
        </div>
      </div>
    </div>
  );
}

function Calendar18() {
  return <Gauge size={15} color="var(--gold-dark)" />;
}

function diasRestantes(dataFim?: string | null): number | null {
  if (!dataFim) return null;
  const hoje = new Date();
  hoje.setHours(0, 0, 0, 0);
  const fim = parseDateValue(dataFim);
  fim.setHours(0, 0, 0, 0);
  return Math.round((fim.getTime() - hoje.getTime()) / 86400000);
}

function formatDiasRestantes(dataFim?: string | null): string {
  const dias = diasRestantes(dataFim);
  if (dias === null) return "Sem data de termino definida";
  if (dias > 1) return `${dias} dias para o termino`;
  if (dias === 1) return "Termina amanha";
  if (dias === 0) return "Termina hoje";
  return `${Math.abs(dias)} dias em atraso`;
}

function PhotoTimeline({ rdos }: { rdos: Rdo[] }) {
  const finalizados = [...rdos]
    .filter((rdo) => rdo.status === "finalizado" || rdo.status === "bloqueado")
    .sort((a, b) => b.data_referencia.localeCompare(a.data_referencia))
    .slice(0, 8);

  if (finalizados.length === 0) {
    return <div className="empty-inline">Nenhuma evidencia fotografica registrada ainda.</div>;
  }

  return (
    <div className="timeline-strip">
      {finalizados.map((rdo) => (
        <div className="timeline-card" key={rdo.id}>
          <div className="timeline-photo">
            <Camera size={26} />
          </div>
          <div className="timeline-card-body">
            <strong>RDO {rdo.numero ?? "-"}</strong>
            <small>{formatDate(rdo.data_referencia)}</small>
          </div>
        </div>
      ))}
    </div>
  );
}

/* ===================== RDOs ===================== */

function RdosView({
  obras,
  selectedObra,
  selectedRdo,
  visibleRdos,
  onSelectObra,
  onSelectRdo,
  onRdoSaved,
  onToast
}: {
  obras: Obra[];
  selectedObra?: Obra;
  selectedRdo?: Rdo;
  visibleRdos: Rdo[];
  onSelectObra: (id: string) => void;
  onSelectRdo: (id: string) => void;
  onRdoSaved: (rdo: Rdo) => void;
  onToast: (message: string) => void;
}) {
  const [draft, setDraft] = useState<Rdo | undefined>(selectedRdo);

  useEffect(() => {
    setDraft(selectedRdo);
  }, [selectedRdo?.id]);

  if (!selectedObra) return <EmptyState title="Nenhuma obra cadastrada" />;

  async function saveDraft() {
    if (!draft) return;
    if (draft.status === "finalizado") {
      onToast("RDO finalizado nao pode ser editado. Reabra antes de alterar.");
      return;
    }
    try {
      const saved = draft.id.startsWith("local-")
        ? await api.post<Rdo>(`/obras/${draft.obra_id}/rdos`, { data_referencia: draft.data_referencia, origem_criacao: "online" })
        : await api.patch<Rdo>(`/rdos/${draft.id}`, draft);
      const complete = draft.id.startsWith("local-") ? { ...draft, id: saved.id } : saved;
      onRdoSaved(complete);
      onToast("RDO salvo na API.");
    } catch {
      queueOperation({ entidade: "rdo", operacao: draft.id.startsWith("local-") ? "create" : "update", payload: draft });
      onRdoSaved(draft);
      onToast("Sem conexao com a API. RDO ficou na fila offline.");
    }
  }

  async function transition(path: "enviar" | "aprovar" | "reprovar" | "reabrir") {
    if (!draft) return;
    if (draft.status === "finalizado" && path !== "reabrir") {
      onToast("RDO finalizado nao pode ser alterado. Reabra antes de continuar.");
      return;
    }
    const payload = path === "reprovar" ? { comentario: "Ajustar informacoes obrigatorias." } : path === "reabrir" ? { justificativa: "Correcoes tecnicas solicitadas." } : { comentario: "Conforme." };
    try {
      const response = await api.post<Rdo>(`/rdos/${draft.id}/${path}`, payload);
      onRdoSaved(response);
      setDraft(response);
      onToast("Fluxo atualizado.");
    } catch {
      queueOperation({ entidade: "rdo", operacao: "update", payload: { id: draft.id, action: path, ...payload } });
      onToast("Acao adicionada a fila offline.");
    }
  }

  function newRdo() {
    const obraId = selectedObra?.id;
    if (!obraId) return;
    const rdo: Rdo = {
      id: `local-${crypto.randomUUID()}`,
      obra_id: obraId,
      data_referencia: new Date().toISOString().slice(0, 10),
      status: "rascunho",
      atividades_executadas: "",
      condicao_climatica: "",
      efetivo: [],
      equipamentos: [],
      autosave_versao: 0
    };
    onRdoSaved(rdo);
    setDraft(rdo);
  }

  function captureLocation() {
    navigator.geolocation?.getCurrentPosition(
      (position) => {
        setDraft((current) =>
          current
            ? {
                ...current,
                latitude: Number(position.coords.latitude.toFixed(6)),
                longitude: Number(position.coords.longitude.toFixed(6))
              }
            : current
        );
        onToast("Coordenadas capturadas.");
      },
      () => onToast("Nao foi possivel capturar GPS.")
    );
  }

  return (
    <div className="split-layout rdo-layout">
      <section className="panel list-panel">
        <div className="section-head compact">
          <h2>RDOs</h2>
          <button className="icon-button" onClick={newRdo} aria-label="Novo RDO">
            <Plus size={18} />
          </button>
        </div>
        <label className="field-label">
          Obra
          <select value={selectedObra.id} onChange={(event) => onSelectObra(event.target.value)}>
            {obras.map((obra) => (
              <option key={obra.id} value={obra.id}>
                {obra.numero_contrato}
              </option>
            ))}
          </select>
        </label>
        <div className="rdo-list">
          {visibleRdos.map((rdo) => (
            <button key={rdo.id} className={classNames("rdo-item", selectedRdo?.id === rdo.id && "selected")} onClick={() => onSelectRdo(rdo.id)}>
              <FileText size={18} />
              <span>
                <strong>RDO {rdo.numero || "novo"}</strong>
                <small>{formatDate(rdo.data_referencia)}</small>
              </span>
              <StatusBadge label={statusLabels[rdo.status]} tone={statusTone(rdo.status)} />
            </button>
          ))}
        </div>
      </section>

      <section className="wide-panel editor-panel">
        {!draft ? (
          <EmptyState title="Selecione ou crie um RDO" />
        ) : (
          <FullRdoForm
            draft={draft}
            selectedObra={selectedObra}
            setDraft={setDraft}
            captureLocation={captureLocation}
            saveDraft={saveDraft}
            transition={transition}
            onToast={onToast}
          />
        )}
      </section>
    </div>
  );
}

function FullRdoForm({
  draft,
  selectedObra,
  setDraft,
  captureLocation,
  saveDraft,
  transition,
  onToast
}: {
  draft: Rdo;
  selectedObra: Obra;
  setDraft: (rdo: Rdo | ((current?: Rdo) => Rdo | undefined)) => void;
  captureLocation: () => void;
  saveDraft: () => Promise<void>;
  transition: (path: "enviar" | "aprovar" | "reprovar" | "reabrir") => Promise<void>;
  onToast: (message: string) => void;
}) {
  const [declarations, setDeclarations] = useState({
    truthful: false,
    immutable: false,
    photos: false
  });

  const activityLength = draft.atividades_executadas?.length || 0;
  const latitude = draft.latitude ?? -8.3912;
  const longitude = draft.longitude ?? -35.0201;
  const statusText = draft.status === "rascunho" ? "Em preenchimento" : statusLabels[draft.status];
  const canFinalize = declarations.truthful && declarations.immutable && declarations.photos && activityLength > 0;
  const isFinalizado = draft.status === "finalizado";

  function updateEfetivo(index: number, key: "funcao" | "quantidade", value: string) {
    const efetivo = draft.efetivo?.length
      ? draft.efetivo
      : [
          { funcao: "Operador de maquinas", quantidade: 3 },
          { funcao: "Pedreiro", quantidade: 5 }
        ];
    const next = efetivo.map((item, itemIndex) =>
      itemIndex === index ? { ...item, [key]: key === "quantidade" ? Number(value) : value } : item
    );
    setDraft({ ...draft, efetivo: next });
  }

  function updateEquipamento(index: number, key: "nome" | "quantidade", value: string) {
    const equipamentos = draft.equipamentos?.length ? draft.equipamentos : [{ nome: "Retroescavadeira", quantidade: 1, horas: 6 }];
    const next = equipamentos.map((item, itemIndex) =>
      itemIndex === index ? { ...item, [key]: key === "quantidade" ? Number(value) : value } : item
    );
    setDraft({ ...draft, equipamentos: next });
  }

  const efetivoRows = draft.efetivo?.length
    ? draft.efetivo
    : [
        { funcao: "Operador de maquinas", quantidade: 3 },
        { funcao: "Pedreiro", quantidade: 5 }
      ];
  const equipamentoRows = draft.equipamentos?.length ? draft.equipamentos : [{ nome: "Retroescavadeira", quantidade: 1, horas: 6 }];

  return (
    <div className="rdo-form-shell">
      {isFinalizado && (
        <div className="rdo-locked-banner">
          <Lock size={18} />
          <div>
            <strong>RDO finalizado e bloqueado para edicao.</strong>
            <span>Para alterar qualquer informacao, reabra o RDO antes.</span>
          </div>
        </div>
      )}

      <fieldset className="rdo-lock-fieldset" disabled={isFinalizado}>
        <section className="rdo-form-card rdo-header-card">
          <div className="rdo-title-row">
            <div className="rdo-logo">
              <FileText size={20} />
            </div>
            <div>
              <h2>SUAPE - Relatorio Diario de Obra</h2>
              <p>Sistema RDO / DINFRA</p>
            </div>
            <span className="rdo-status">
              <span /> {statusText}
            </span>
          </div>
          <div className="rdo-meta-grid">
            <Info label="Obra / Contrato" value={`${selectedObra.numero_contrato} - ${selectedObra.objeto_contratual}`} />
            <label>
              Data de referencia
              <input type="date" value={draft.data_referencia} onChange={(event) => setDraft({ ...draft, data_referencia: event.target.value })} />
            </label>
            <Info label="Empresa executora" value={selectedObra.empresa_contratada} />
            <Info label="Fiscal SUAPE" value="Eng. Marcos Lima" />
            <Info label="Fiscal externo" value={selectedObra.fiscal_externo_id ? "Eng. Ana Paula Costa" : "Nao vinculado"} />
          </div>
        </section>

        <div className="rdo-warning">
          <AlertTriangle size={18} />
          <strong>Somente um RDO por dia por obra. Apos clicar em Finalizar, o documento torna-se imutavel.</strong>
        </div>

        <RdoSection title="Condicoes climaticas" aside="capturado automaticamente via GPS">
          <div className="weather-grid">
            <WeatherTile label="Condicao" value={draft.condicao_climatica || "Parcialmente nublado"} />
            <WeatherTile label="Temperatura" value="29°C" />
            <WeatherTile label="Umidade" value="74%" />
            <WeatherTile label="Vento" value="14 km/h" />
            <WeatherTile label="Latitude" value={`${latitude.toFixed(4)}°`} />
            <WeatherTile label="Longitude" value={`${longitude.toFixed(4)}°`} />
          </div>
          <div className="rdo-muted-line">
            <Check size={14} /> Dados gerados pela API OpenWeather + GPS do dispositivo, nao editaveis
          </div>
        </RdoSection>

        <RdoSection title="Efetivo mobilizado" required>
          <div className="rdo-repeat-list">
            {efetivoRows.map((item, index) => (
              <div className="rdo-repeat-row" key={`${item.funcao}-${index}`}>
                <input value={item.funcao} onChange={(event) => updateEfetivo(index, "funcao", event.target.value)} />
                <input value={item.quantidade} type="number" min="0" onChange={(event) => updateEfetivo(index, "quantidade", event.target.value)} />
                <button className="icon-button" aria-label="Remover funcao">
                  <X size={16} />
                </button>
              </div>
            ))}
          </div>
          <button
            className="secondary-button compact-button"
            onClick={() => setDraft({ ...draft, efetivo: [...efetivoRows, { funcao: "Nova funcao", quantidade: 1 }] })}
          >
            <Plus size={15} /> Adicionar funcao
          </button>
        </RdoSection>

        <RdoSection title="Equipamentos utilizados">
          <div className="rdo-repeat-list">
            {equipamentoRows.map((item, index) => (
              <div className="rdo-repeat-row equipment" key={`${item.nome}-${index}`}>
                <input value={item.nome} onChange={(event) => updateEquipamento(index, "nome", event.target.value)} />
                <input value={item.quantidade} type="number" min="0" onChange={(event) => updateEquipamento(index, "quantidade", event.target.value)} />
                <button className="icon-button" aria-label="Remover equipamento">
                  <X size={16} />
                </button>
              </div>
            ))}
          </div>
          <button
            className="secondary-button compact-button"
            onClick={() => setDraft({ ...draft, equipamentos: [...equipamentoRows, { nome: "Novo equipamento", quantidade: 1 }] })}
          >
            <Plus size={15} /> Adicionar equipamento
          </button>
        </RdoSection>

        <RdoSection title="Atividades executadas" required>
          <textarea
            className="large-rdo-textarea"
            maxLength={2000}
            value={draft.atividades_executadas || ""}
            onChange={(event) => setDraft({ ...draft, atividades_executadas: event.target.value })}
            placeholder="Descreva as atividades executadas no dia..."
          />
          <div className="char-count">{activityLength}/2000</div>
        </RdoSection>

        <RdoSection title="Ocorrencias e nao conformidades">
          <span className="small-label">Tipo de ocorrencia</span>
          <div className="chip-row">
            {["Chuva", "Nao conformidade", "Paralisacao", "Acidente", "Falha de equip."].map((chip) => (
              <button key={chip} className={classNames("choice-chip", chip === "Nao conformidade" && "selected")}>
                {chip}
              </button>
            ))}
          </div>
          <label>
            Descricao
            <textarea
              value={draft.nao_conformidades || draft.ocorrencias || ""}
              onChange={(event) => setDraft({ ...draft, nao_conformidades: event.target.value, ocorrencias: event.target.value })}
              placeholder="Preencher se houver ocorrencia"
            />
          </label>
        </RdoSection>

        <RdoSection title="Fotos e videos" aside="min. 1 foto obrigatoria" dangerAside>
          <div className="permission-warning">
            <Camera size={18} />
            <span>Camera e localizacao GPS sao necessarias para registrar as evidencias.</span>
            <button className="secondary-button" onClick={captureLocation}>Conceder permissoes</button>
          </div>
          <div className="media-grid">
            <MediaThumb title="foto 1" coords="-8.3912, -35.0201" time="17/06/2026 08:14:32" />
            <MediaThumb title="foto 2" coords="-8.3915, -35.0198" time="17/06/2026 10:42:07" />
          </div>
          <div className="rdo-warning small">
            <AlertTriangle size={16} />
            Fotos devem ser tiradas diretamente pelo app. Upload da galeria nao e permitido.
          </div>
          <button className="secondary-button full-width" onClick={() => onToast("Fluxo de camera pronto para conectar ao POST /rdos/{rdo_id}/midias.")}>
            <Camera size={16} /> Tirar foto / gravar video
          </button>
          <div className="rdo-muted-line">Max. 50 fotos - 3 videos de ate 2 min - GPS e hora capturados automaticamente</div>
        </RdoSection>

        <RdoSection title="Anexos complementares" aside="Sem dados de localizacao obrigatorios">
          <button className="attachment-drop" onClick={() => onToast("Anexos usam upload permitido nesta secao.")}>
            <UploadCloud size={18} /> Anexar documentos (PDF, imagens)
          </button>
          <div className="rdo-muted-line">ART/RRT, laudos tecnicos, projetos - upload da galeria permitido apenas nesta secao</div>
        </RdoSection>

        <RdoSection title="Comentarios gerais">
          <textarea
            value={draft.comentarios || ""}
            onChange={(event) => setDraft({ ...draft, comentarios: event.target.value })}
            placeholder="Observacoes adicionais, pontos de atencao para o fiscal..."
          />
        </RdoSection>

        <RdoSection title="Declaracao do responsavel">
          <div className="declaration-list">
            <label className="declaration-row">
              <input type="checkbox" checked={declarations.truthful} onChange={(event) => setDeclarations({ ...declarations, truthful: event.target.checked })} />
              <span>Declaro que todas as informacoes registradas neste RDO sao verdadeiras e correspondem ao executado na obra na data indicada.</span>
            </label>
            <label className="declaration-row">
              <input type="checkbox" checked={declarations.immutable} onChange={(event) => setDeclarations({ ...declarations, immutable: event.target.checked })} />
              <span>Estou ciente de que apos finalizar este relatorio, nenhuma alteracao sera possivel sem reabertura autorizada.</span>
            </label>
            <label className="declaration-row">
              <input type="checkbox" checked={declarations.photos} onChange={(event) => setDeclarations({ ...declarations, photos: event.target.checked })} />
              <span>As fotos foram tiradas no local da obra nesta data e refletem o estado real do avanco fisico.</span>
            </label>
          </div>
        </RdoSection>
      </fieldset>

      <div className="rdo-final-actions">
        {!isFinalizado && (
          <>
            <button className="secondary-button" onClick={() => void saveDraft()}>
              <Check size={16} /> Salvar rascunho
            </button>
            <button className="primary-button" disabled={!canFinalize} onClick={() => void transition("enviar")}>
              <Send size={16} /> Finalizar e enviar para revisao
            </button>
            <button className="secondary-button" onClick={() => void transition("aprovar")}>
              <ClipboardCheck size={16} /> Aprovar
            </button>
            <button className="danger-button" onClick={() => void transition("reprovar")}>
              <AlertTriangle size={16} /> Reprovar
            </button>
          </>
        )}
        <button className="secondary-button" onClick={() => void transition("reabrir")}>
          <Lock size={16} /> Reabrir
        </button>
      </div>
    </div>
  );
}

function RdoSection({
  title,
  children,
  required,
  aside,
  dangerAside
}: {
  title: string;
  children: ReactNode;
  required?: boolean;
  aside?: string;
  dangerAside?: boolean;
}) {
  return (
    <section className="rdo-form-card">
      <div className="rdo-section-title">
        <span className="section-check" />
        <strong>{title}</strong>
        {required && <em>obrigatorio</em>}
        {aside && <small className={classNames(dangerAside && "danger")}>{aside}</small>}
      </div>
      {children}
    </section>
  );
}

function WeatherTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="weather-tile">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function MediaThumb({ title, coords, time }: { title: string; coords: string; time: string }) {
  return (
    <div className="media-thumb">
      <div className="media-placeholder">
        <Camera size={24} />
        <span>{title}</span>
      </div>
      <div className="media-meta">
        <span>{coords}</span>
        <span>{time}</span>
        <span>metadados bloqueados</span>
      </div>
    </div>
  );
}

function UsuariosView({
  users,
  obras,
  currentUser,
  onToast,
  onUsersChange
}: {
  users: User[];
  obras: Obra[];
  currentUser: User;
  onToast: (message: string) => void;
  onUsersChange: Dispatch<SetStateAction<User[]>>;
}) {
  const [showCreate, setShowCreate] = useState(false);
  const [creating, setCreating] = useState(false);
  const [novo, setNovo] = useState({ nome: "", email: "", password: "", role: "fornecedor" as Role });
  const [permUser, setPermUser] = useState<User | null>(null);

  async function criarUsuario() {
    if (!novo.nome || !novo.email || !novo.password) {
      onToast("Preencha nome, e-mail e senha.");
      return;
    }
    setCreating(true);
    try {
      const created = await api.post<User>("/users", novo);
      onUsersChange((current) => [created, ...current]);
      onToast("Usuario criado. Aguardando aprovacao.");
      setShowCreate(false);
      setNovo({ nome: "", email: "", password: "", role: "fornecedor" });
    } catch {
      const localUser: User = {
        id: `local-${crypto.randomUUID()}`,
        nome: novo.nome,
        email: novo.email,
        role: novo.role,
        is_active: false
      };
      onUsersChange((current) => [localUser, ...current]);
      onToast("API indisponivel: usuario criado apenas localmente (modo demo).");
      setShowCreate(false);
      setNovo({ nome: "", email: "", password: "", role: "fornecedor" });
    } finally {
      setCreating(false);
    }
  }

  async function aprovarUsuario(user: User) {
    try {
      await api.patch(`/users/${user.id}/ativar`);
    } catch {
      onToast("API indisponivel: aprovacao aplicada apenas localmente.");
    }
    onUsersChange((current) => current.map((item) => (item.id === user.id ? { ...item, is_active: true } : item)));
    onToast(`${user.nome} aprovado e ativado.`);
  }

  async function removerUsuario(user: User) {
    if (!window.confirm(`Desativar o acesso de ${user.nome}?`)) return;
    try {
      await api.patch(`/users/${user.id}/desativar`);
    } catch {
      onToast("API indisponivel: remocao aplicada apenas localmente.");
    }
    onUsersChange((current) => current.map((item) => (item.id === user.id ? { ...item, is_active: false } : item)));
    onToast(`${user.nome} foi removido/desativado.`);
  }

  return (
    <div className="wide-panel">
      <div className="section-head">
        <div>
          <p className="eyebrow">Governanca de acesso</p>
          <h2>Usuarios, perfis e permissoes individuais</h2>
        </div>
        <button className="primary-button" onClick={() => setShowCreate((value) => !value)}>
          <Plus size={16} /> Novo usuario
        </button>
      </div>

      {showCreate && (
        <div className="inline-form-card">
          <div className="form-grid one-col">
            <label>
              Nome
              <input value={novo.nome} onChange={(event) => setNovo({ ...novo, nome: event.target.value })} />
            </label>
            <label>
              E-mail
              <input type="email" value={novo.email} onChange={(event) => setNovo({ ...novo, email: event.target.value })} />
            </label>
            <label>
              Senha provisoria
              <input type="password" value={novo.password} onChange={(event) => setNovo({ ...novo, password: event.target.value })} />
            </label>
            <label>
              Cargo
              <select value={novo.role} onChange={(event) => setNovo({ ...novo, role: event.target.value as Role })}>
                {Object.entries(roleLabels).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="actions-bar">
            <button className="primary-button" disabled={creating} onClick={() => void criarUsuario()}>
              {creating ? <Loader2 className="spin" size={16} /> : <Check size={16} />} Criar usuario
            </button>
            <button className="secondary-button" onClick={() => setShowCreate(false)}>
              <X size={16} /> Cancelar
            </button>
          </div>
        </div>
      )}

      <div className="table users-table">
        <div className="table-row table-head">
          <span>Usuario</span>
          <span>E-mail</span>
          <span>Cargo</span>
          <span>Situacao</span>
          <span>Acoes</span>
        </div>
        {users.map((user) => (
          <div className="table-row" key={user.id}>
            <span>{user.nome}</span>
            <span>{user.email}</span>
            <span>{roleLabels[user.role]}</span>
            <StatusBadge label={user.is_active ? "Ativo" : "Pendente"} tone={user.is_active ? "success" : "warning"} />
            <span className="row-actions">
              {!user.is_active && (
                <button className="icon-button" title="Aprovar usuario" onClick={() => void aprovarUsuario(user)}>
                  <UserCheck size={16} />
                </button>
              )}
              {user.is_active && user.id !== currentUser.id && (
                <button className="icon-button" title="Remover/desativar" onClick={() => void removerUsuario(user)}>
                  <Ban size={16} />
                </button>
              )}
              <button className="icon-button" title="Controlar permissoes" onClick={() => setPermUser(user)}>
                <SlidersHorizontal size={16} />
              </button>
            </span>
          </div>
        ))}
      </div>

      {permUser && (
        <PermissoesDrawer user={permUser} onClose={() => setPermUser(null)} onToast={onToast} onUsersChange={onUsersChange} />
      )}
    </div>
  );
}

function PermissoesDrawer({
  user,
  onClose,
  onToast,
  onUsersChange
}: {
  user: User;
  onClose: () => void;
  onToast: (message: string) => void;
  onUsersChange: Dispatch<SetStateAction<User[]>>;
}) {
  const [capacidades, setCapacidades] = useState<Capacidade[]>(demoCapacidades);
  const [estado, setEstado] = useState<Record<string, boolean | null>>(user.permissoes_extra || {});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let active = true;
    api
      .get<Capacidade[]>("/users/capacidades-disponiveis")
      .then((response) => {
        if (active) setCapacidades(response);
      })
      .catch(() => undefined);
    api
      .get<Record<string, boolean>>(`/users/${user.id}/permissoes-extra`)
      .then((response) => {
        if (active) setEstado(response);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [user.id]);

  function valorAtual(chave: string): "padrao" | "concede" | "revoga" {
    const valor = estado[chave];
    if (valor === true) return "concede";
    if (valor === false) return "revoga";
    return "padrao";
  }

  function setValor(chave: string, opcao: "padrao" | "concede" | "revoga") {
    setEstado((current) => ({
      ...current,
      [chave]: opcao === "padrao" ? null : opcao === "concede"
    }));
  }

  async function salvar() {
    setSaving(true);
    const permissoes: Record<string, boolean | null> = {};
    for (const cap of capacidades) {
      const valor = estado[cap.chave];
      permissoes[cap.chave] = valor === undefined ? null : valor;
    }
    try {
      await api.patch(`/users/${user.id}/permissoes-extra`, { permissoes });
      onToast(`Permissoes de ${user.nome} atualizadas.`);
    } catch {
      onToast("API indisponivel: permissoes ajustadas apenas localmente.");
    }
    const limpo: Record<string, boolean> = {};
    Object.entries(permissoes).forEach(([chave, valor]) => {
      if (valor !== null && valor !== undefined) limpo[chave] = valor;
    });
    onUsersChange((current) => current.map((item) => (item.id === user.id ? { ...item, permissoes_extra: limpo } : item)));
    setSaving(false);
    onClose();
  }

  return (
    <div className="drawer-overlay" onClick={onClose}>
      <div className="drawer-panel" onClick={(event) => event.stopPropagation()}>
        <div className="section-head compact">
          <div>
            <p className="eyebrow">{roleLabels[user.role]}</p>
            <h2>{user.nome}</h2>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Fechar">
            <X size={18} />
          </button>
        </div>
        <p className="ai-answer">
          Ajuste o acesso deste usuario independente do cargo dele. "Padrao do cargo" segue a regra geral do perfil;
          "Conceder" libera mesmo que o cargo nao tenha; "Revogar" bloqueia mesmo que o cargo permita.
        </p>
        <div className="capacidade-list">
          {capacidades.map((cap) => (
            <div className="capacidade-row" key={cap.chave}>
              <span>{cap.label}</span>
              <select value={valorAtual(cap.chave)} onChange={(event) => setValor(cap.chave, event.target.value as "padrao" | "concede" | "revoga")}>
                <option value="padrao">Padrao do cargo</option>
                <option value="concede">Conceder</option>
                <option value="revoga">Revogar</option>
              </select>
            </div>
          ))}
        </div>
        <div className="actions-bar">
          <button className="primary-button full-width" disabled={saving} onClick={() => void salvar()}>
            {saving ? <Loader2 className="spin" size={16} /> : <Check size={16} />} Salvar permissoes
          </button>
        </div>
      </div>
    </div>
  );
}

function RelatoriosView({ obras, selectedObra, onToast }: { obras: Obra[]; selectedObra?: Obra; onToast: (message: string) => void }) {
  const [obraId, setObraId] = useState(selectedObra?.id || obras[0]?.id || "");
  const [start, setStart] = useState("2026-06-01");
  const [end, setEnd] = useState("2026-06-18");
  const currentObra = obras.find((obra) => obra.id === obraId);

  function download(path: string, filename: string) {
    api
      .get<Blob>(path)
      .then((blob) => {
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = filename;
        link.click();
        URL.revokeObjectURL(url);
      })
      .catch(() => onToast("API indisponivel para gerar PDF agora."));
  }

  return (
    <div className="split-grid">
      <section className="panel">
        <div className="section-head compact">
          <h2>PDF consolidado</h2>
          <Download size={18} />
        </div>
        <div className="form-grid one-col">
          <label>
            Obra
            <select value={obraId} onChange={(event) => setObraId(event.target.value)}>
              {obras.map((obra) => (
                <option key={obra.id} value={obra.id}>
                  {obra.numero_contrato}
                </option>
              ))}
            </select>
          </label>
          <label>
            Inicio
            <input type="date" value={start} onChange={(event) => setStart(event.target.value)} />
          </label>
          <label>
            Fim
            <input type="date" value={end} onChange={(event) => setEnd(event.target.value)} />
          </label>
          <button className="primary-button" onClick={() => download(`/relatorios/obras/${obraId}/consolidado?data_inicio=${start}&data_fim=${end}`, "rdo-consolidado.pdf")}>
            <Download size={16} /> Gerar consolidado
          </button>
        </div>
      </section>
      <section className="panel">
        <div className="section-head compact">
          <h2>Indicadores</h2>
          <Gauge size={18} />
        </div>
        <div className="metric-list">
          <Info label="Contrato" value={currentObra?.numero_contrato} />
          <Info label="Empresa" value={currentObra?.empresa_contratada} />
          <Info label="SLA medio" value="18h por etapa" />
          <Info label="PDF automatico" value="Apos ultima aprovacao" />
        </div>
      </section>
    </div>
  );
}

function AuditoriaView({ logs }: { logs: AuditLog[] }) {
  const [registros, setRegistros] = useState<AuditLog[]>(logs || []);
  const [resumo, setResumo] = useState<AuditResumo | null>(null);
  const [loading, setLoading] = useState(false);
  const [usandoApi, setUsandoApi] = useState(false);
  const [expandido, setExpandido] = useState<string | null>(null);

  const [filtroTabela, setFiltroTabela] = useState("");
  const [filtroAcao, setFiltroAcao] = useState("");
  const [dataInicio, setDataInicio] = useState("");
  const [dataFim, setDataFim] = useState("");

  async function carregar() {
    setLoading(true);
    try {
      const params = new URLSearchParams({ por_pagina: "100" });
      if (filtroTabela) params.set("tabela", filtroTabela);
      if (filtroAcao) params.set("operacao", filtroAcao);
      if (dataInicio) params.set("data_inicio", dataInicio);
      if (dataFim) params.set("data_fim", dataFim);

      const [logsResponse, resumoResponse] = await Promise.all([
        api.get<AuditLog[] | { dados?: AuditLog[]; items?: AuditLog[] }>(`/auditoria?${params.toString()}`),
        api.get<AuditResumo>("/auditoria/resumo")
      ]);
      setRegistros(Array.isArray(logsResponse) ? logsResponse : logsResponse.dados || logsResponse.items || []);
      setResumo(resumoResponse);
      setUsandoApi(true);
    } catch {
      setUsandoApi(false);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void carregar();
  }, []);

  function exportarCsv() {
    const params = new URLSearchParams({ formato: "csv" });
    if (filtroTabela) params.set("tabela", filtroTabela);
    if (dataInicio) params.set("data_inicio", dataInicio);
    if (dataFim) params.set("data_fim", dataFim);
    api
      .get<Blob>(`/auditoria/exportar?${params.toString()}`)
      .then((blob) => {
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = "auditoria.csv";
        link.click();
        URL.revokeObjectURL(url);
      })
      .catch(() => undefined);
  }

  const tabelasDisponiveis = resumo?.por_tabela.map((item) => item.table_name) || Array.from(new Set(registros.map((r) => r.table_name)));
  const acoesDisponiveis = resumo?.por_acao.map((item) => item.action) || Array.from(new Set(registros.map((r) => r.action)));

  return (
    <div className="page-grid">
      {resumo && (
        <section className="kpi-grid">
          <Kpi icon={<History />} label="Eventos no periodo" value={resumo.totais.total_eventos} tone="blue" />
          <Kpi icon={<Users />} label="Usuarios distintos" value={resumo.totais.usuarios_distintos} tone="gold" />
          <Kpi icon={<AlertTriangle />} label="Exclusoes" value={resumo.totais.exclusoes} tone="red" />
          <Kpi icon={<Bot />} label="Eventos de sistema" value={resumo.totais.eventos_sistema} tone="green" />
        </section>
      )}

      <div className="wide-panel">
        <div className="section-head">
          <div>
            <p className="eyebrow">Trilha imutavel</p>
            <h2>Auditoria de acoes {usandoApi ? `(${registros.length} registros)` : "(modo demo)"}</h2>
          </div>
          <button className="secondary-button" onClick={exportarCsv}>
            <Download size={16} /> Exportar CSV
          </button>
        </div>

        <div className="filter-bar">
          <label className="field-label">
            Tabela
            <select value={filtroTabela} onChange={(event) => setFiltroTabela(event.target.value)}>
              <option value="">Todas</option>
              {tabelasDisponiveis.map((tabela) => (
                <option key={tabela} value={tabela}>
                  {auditResourceLabel(tabela)}
                </option>
              ))}
            </select>
          </label>
          <label className="field-label">
            Acao
            <select value={filtroAcao} onChange={(event) => setFiltroAcao(event.target.value)}>
              <option value="">Todas</option>
              {acoesDisponiveis.map((acao) => (
                <option key={acao} value={acao}>
                  {auditActionLabel(acao)}
                </option>
              ))}
            </select>
          </label>
          <label className="field-label">
            De
            <input type="date" value={dataInicio} onChange={(event) => setDataInicio(event.target.value)} />
          </label>
          <label className="field-label">
            Até
            <input type="date" value={dataFim} onChange={(event) => setDataFim(event.target.value)} />
          </label>
          <button className="primary-button" onClick={() => void carregar()} disabled={loading}>
            {loading ? <Loader2 className="spin" size={16} /> : <Search size={16} />} Filtrar
          </button>
        </div>

        {resumo && (
          <div className="audit-top-row">
            <div className="audit-mini-card">
              <strong>Tabelas mais auditadas</strong>
              <div className="chip-row">
                {resumo.por_tabela.slice(0, 6).map((item) => (
                  <span className="choice-chip" key={item.table_name}>
                    {auditResourceLabel(item.table_name)} ({item.total})
                  </span>
                ))}
              </div>
            </div>
            <div className="audit-mini-card">
              <strong>Usuarios mais ativos</strong>
              <div className="chip-row">
                {resumo.top_usuarios.slice(0, 6).map((item) => (
                  <span className="choice-chip" key={item.user_id || "sistema"}>
                    {item.nome} ({item.total})
                  </span>
                ))}
              </div>
            </div>
          </div>
        )}

        <div className="audit-event-list">
          {registros.map((log) => (
            <div className="audit-event" key={log.id}>
              <button className="audit-event-main" onClick={() => setExpandido(expandido === log.id ? null : log.id)}>
                <span className={classNames("audit-event-icon", auditTone(log.action))}>
                  <History size={17} />
                </span>
                <span className="audit-event-copy">
                  <strong>{auditEventTitle(log)}</strong>
                  <small>
                    {log.anonimizado ? "Usuario anonimizado" : log.user_nome || "Sistema"} • {formatDateTime(log.created_at)}
                  </small>
                </span>
                <span className="audit-event-side">
                  <StatusBadge label={auditActionLabel(log.action)} tone={auditTone(log.action)} />
                  <small>{auditResourceLabel(log.table_name)}</small>
                </span>
              </button>
              {expandido === log.id && (
                <div className="audit-detail">
                  <div className="audit-change-list">
                    <small>O que mudou</small>
                    {auditChanges(log).length > 0 ? (
                      auditChanges(log).map((change) => (
                        <div className="audit-change-row" key={change.label}>
                          <span>{change.label}</span>
                          <strong>{change.before}</strong>
                          <ChevronRight size={14} />
                          <strong>{change.after}</strong>
                        </div>
                      ))
                    ) : (
                      <div className="audit-empty-detail">Nao ha campos detalhados para este evento.</div>
                    )}
                  </div>
                  <div className="audit-detail-meta">
                    <Info label="E-mail" value={log.anonimizado ? "—" : log.user_email} />
                    <Info label="Origem" value={log.ip_address || "Nao informado"} />
                    <Info label="Dispositivo" value={shortUserAgent(log.user_agent)} />
                    <Info label="Registro" value={log.record_id?.slice(0, 8) || "—"} />
                  </div>
                </div>
              )}
            </div>
          ))}
          {registros.length === 0 && <EmptyState title="Nenhum registro de auditoria encontrado" />}
        </div>
      </div>
    </div>
  );
}

function auditResourceLabel(tableName?: string) {
  const labels: Record<string, string> = {
    rdos: "RDOs",
    rdo_midias: "Evidencias",
    obras: "Contratos",
    users: "Usuarios",
    assinaturas: "Assinaturas",
    notificacoes: "Notificacoes",
    user_obra_permissao: "Acessos",
    audit_log: "Auditoria"
  };
  return labels[tableName || ""] || titleize(tableName || "Registro");
}

function auditResourceSingular(tableName?: string) {
  const labels: Record<string, string> = {
    rdos: "RDO",
    rdo_midias: "Evidencia",
    obras: "Contrato",
    users: "Usuario",
    assinaturas: "Assinatura",
    notificacoes: "Notificacao",
    user_obra_permissao: "Acesso",
    audit_log: "Auditoria"
  };
  return labels[tableName || ""] || titleize(tableName || "Registro");
}

function auditActionLabel(action?: string) {
  const normalized = (action || "").toLowerCase();
  if (normalized.includes("aprovar")) return "Aprovou";
  if (normalized.includes("reprovar")) return "Reprovou";
  if (normalized.includes("bloque")) return "Bloqueou";
  if (normalized.includes("reabr")) return "Reabriu";
  if (normalized.includes("delete") || normalized.includes("exclu")) return "Excluiu";
  if (normalized.includes("insert") || normalized.includes("create") || normalized.includes("criar")) return "Criou";
  if (normalized.includes("update") || normalized.includes("editar") || normalized.includes("alter")) return "Atualizou";
  if (normalized.includes("login")) return "Entrou";
  return titleize(action || "Evento");
}

function auditEventTitle(log: AuditLog) {
  const action = auditActionLabel(log.action).toLowerCase();
  const resource = auditResourceSingular(log.table_name);
  if (action === "aprovou") return `${resource} ${auditAdjective(log.table_name, "aprovado")}`;
  if (action === "reprovou") return `${resource} ${auditAdjective(log.table_name, "reprovado")}`;
  if (action === "bloqueou") return `${resource} ${auditAdjective(log.table_name, "bloqueado")}`;
  if (action === "reabriu") return `${resource} ${auditAdjective(log.table_name, "reaberto")}`;
  if (action === "excluiu") return `${resource} ${auditAdjective(log.table_name, "excluido")}`;
  if (action === "criou") return `${resource} ${auditAdjective(log.table_name, "criado")}`;
  if (action === "atualizou") return `${resource} ${auditAdjective(log.table_name, "atualizado")}`;
  return `${resource}: ${auditActionLabel(log.action)}`;
}

function auditAdjective(tableName: string | undefined, masculine: string) {
  const feminineTables = new Set(["rdo_midias", "assinaturas", "notificacoes"]);
  return feminineTables.has(tableName || "") ? masculine.replace(/o$/, "a") : masculine;
}

function auditTone(action?: string): "success" | "warning" | "danger" | "neutral" | "info" {
  const normalized = (action || "").toLowerCase();
  if (normalized.includes("delete") || normalized.includes("exclu") || normalized.includes("reprovar")) return "danger";
  if (normalized.includes("update") || normalized.includes("alter") || normalized.includes("bloque")) return "warning";
  if (normalized.includes("aprovar") || normalized.includes("insert") || normalized.includes("create") || normalized.includes("criar")) return "success";
  return "info";
}

function auditChanges(log: AuditLog) {
  const oldData = log.old_data || {};
  const newData = log.new_data || {};
  const keys = Array.from(new Set([...Object.keys(oldData), ...Object.keys(newData)]))
    .filter((key) => !["id", "created_at", "updated_at", "deleted_at"].includes(key))
    .slice(0, 8);

  return keys.map((key) => ({
    label: auditFieldLabel(key),
    before: formatAuditValue(oldData[key]),
    after: formatAuditValue(newData[key])
  }));
}

function auditFieldLabel(key: string) {
  const labels: Record<string, string> = {
    numero_contrato: "Contrato",
    objeto_contratual: "Objeto",
    empresa_contratada: "Empresa",
    responsavel_empresa: "Responsavel",
    status: "Situacao",
    atividades_executadas: "Atividades",
    condicao_climatica: "Clima",
    ocorrencias: "Ocorrencias",
    paralisacoes: "Paralisacoes",
    nao_conformidades: "Nao conformidades",
    comentarios: "Comentarios",
    data_referencia: "Data do RDO",
    data_inicio: "Inicio",
    data_fim: "Termino",
    role: "Perfil",
    email: "E-mail",
    nome: "Nome",
    storage_path: "Arquivo",
    descricao: "Descricao"
  };
  return labels[key] || titleize(key);
}

function formatAuditValue(value: unknown) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Sim" : "Nao";
  if (typeof value === "number") return String(value);
  if (typeof value === "string") {
    if (/^\d{4}-\d{2}-\d{2}/.test(value)) return formatDate(value.slice(0, 10));
    return value.length > 56 ? `${value.slice(0, 56)}...` : value;
  }
  if (Array.isArray(value)) return `${value.length} item(ns)`;
  if (typeof value === "object") return "Preenchido";
  return String(value);
}

function shortUserAgent(value?: string | null) {
  if (!value) return "Nao informado";
  if (value.includes("Mobile")) return "Celular ou tablet";
  if (value.includes("Chrome")) return "Navegador Chrome";
  if (value.includes("Safari")) return "Navegador Safari";
  if (value.includes("Firefox")) return "Navegador Firefox";
  return "Navegador";
}

function titleize(value: string) {
  return value
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function IaView({ selectedObra, selectedRdo, onToast }: { selectedObra?: Obra; selectedRdo?: Rdo; onToast: (message: string) => void }) {
  const [prompt, setPrompt] = useState("Verifique inconsistencias neste RDO e sugira um texto de fechamento tecnico.");
  const [answer, setAnswer] = useState("A IA revisa atividades, clima, ocorrencias, anexos e historico da obra para apoiar fiscais e fornecedores.");
  const [loading, setLoading] = useState(false);

  async function askIa() {
    setLoading(true);
    try {
      const response = await api.post<{ resposta?: string; answer?: string }>("/ia/chat", {
        mensagem: prompt,
        obra_id: selectedObra?.id,
        rdo_id: selectedRdo?.id
      });
      setAnswer(response.resposta || response.answer || "Analise concluida.");
    } catch {
      setAnswer("Modo demonstracao: o RDO possui evidencias de clima, atividades e coordenadas. Antes da aprovacao final, confira anexos, ART/RRT e nao conformidades pendentes.");
      onToast("IA local de demonstracao usada porque a API nao respondeu.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="split-grid">
      <section className="panel">
        <div className="section-head compact">
          <h2>Assistente tecnico</h2>
          <Sparkles size={18} />
        </div>
        <label className="field-label">
          Pergunta
          <textarea value={prompt} onChange={(event) => setPrompt(event.target.value)} />
        </label>
        <button className="primary-button" onClick={() => void askIa()} disabled={loading}>
          {loading ? <Loader2 className="spin" size={16} /> : <MessageSquareText size={16} />}
          Analisar
        </button>
      </section>
      <section className="panel">
        <div className="section-head compact">
          <h2>Resposta</h2>
          <Bot size={18} />
        </div>
        <p className="ai-answer">{answer}</p>
      </section>
    </div>
  );
}

function SyncView({
  apiUrlDraft,
  setApiUrlDraft,
  onApiUrlSubmit,
  notifications,
  onToast,
  reload,
  loading
}: {
  apiUrlDraft: string;
  setApiUrlDraft: (value: string) => void;
  onApiUrlSubmit: (event: FormEvent) => void;
  notifications: NotificationItem[];
  onToast: (message: string) => void;
  reload: () => Promise<void>;
  loading: boolean;
}) {
  const [queueSize, setQueueSize] = useState(getQueue().length);
  const deviceId = useMemo(() => getDeviceId(), []);

  async function syncQueue() {
    const queue = getQueue();
    if (!queue.length) {
      onToast("Fila offline vazia.");
      return;
    }
    try {
      await api.post("/sync", { operacoes: queue, dispositivo_id: deviceId });
      clearQueue();
      setQueueSize(0);
      onToast("Fila sincronizada.");
      await reload();
    } catch {
      onToast("Nao foi possivel sincronizar agora.");
    }
  }

  return (
    <div className="split-grid">
      <section className="panel">
        <div className="section-head compact">
          <h2>Sincronizacao</h2>
          <RefreshCcw size={18} />
        </div>
        <div className="metric-list">
          <Info label="Dispositivo" value={deviceId.slice(0, 13)} />
          <Info label="Fila offline" value={`${queueSize} operacoes`} />
          <Info label="Service worker" value={"Ativo para cache do app"} />
        </div>
        <div className="actions-bar">
          <button className="primary-button" onClick={() => void syncQueue()}>
            <RefreshCcw size={16} /> Sincronizar
          </button>
          <button className="secondary-button" onClick={() => void reload()} disabled={loading}>
            {loading ? <Loader2 className="spin" size={16} /> : <Cloud size={16} />} Recarregar API
          </button>
        </div>
        <form className="form-grid one-col" onSubmit={onApiUrlSubmit}>
          <label>
            URL da API
            <input value={apiUrlDraft} onChange={(event) => setApiUrlDraft(event.target.value)} />
          </label>
          <button className="secondary-button" type="submit">
            <Check size={16} /> Salvar API
          </button>
        </form>
      </section>
      <section className="panel">
        <div className="section-head compact">
          <h2>Notificacoes</h2>
          <Bell size={18} />
        </div>
        <div className="stack">
          {notifications.map((item) => (
            <div className={classNames("notification", !item.lida && "unread")} key={item.id}>
              <strong>{item.titulo}</strong>
              <span>{item.mensagem}</span>
              <small>{formatDateTime(item.created_at)}</small>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function Kpi({ icon, label, value, tone }: { icon: ReactNode; label: string; value: ReactNode; tone: "blue" | "gold" | "red" | "green" }) {
  return (
    <div className={classNames("kpi-card", tone)}>
      <div className="kpi-icon">{icon}</div>
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function Info({ label, value }: { label: string; value?: ReactNode }) {
  return (
    <div className="info">
      <span>{label}</span>
      <strong>{value || "-"}</strong>
    </div>
  );
}

function StatusBadge({ label, tone }: { label: string; tone: "success" | "warning" | "danger" | "neutral" | "info" }) {
  return <span className={classNames("status-badge", tone)}>{label}</span>;
}

function statusTone(status: RdoStatus): "success" | "warning" | "danger" | "neutral" | "info" {
  if (["finalizado", "bloqueado"].includes(status)) return "success";
  if (["em_revisao_externo", "em_aprovacao_suape", "em_assinatura"].includes(status)) return "warning";
  if (["reprovado", "excluido"].includes(status)) return "danger";
  if (status === "rascunho") return "info";
  return "neutral";
}

function EmptyState({ title }: { title: string }) {
  return (
    <div className="empty-state">
      <FileText size={32} />
      <strong>{title}</strong>
    </div>
  );
}
