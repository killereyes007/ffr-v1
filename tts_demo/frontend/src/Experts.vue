<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import FonKeyboard from "./FonKeyboard.vue";
import { applyFonKey, type FonKey } from "./fonInput";
import XoIcon from "./XoIcon.vue";
import XoLogo from "./XoLogo.vue";
import { setTheme, themePref, type ThemePref } from "./theme";
import DataTable from "./DataTable.vue";
import Select2 from "./Select2.vue";

// Espace experts : file de relecture réelle. Accès : <url du jeu>#/experts
// Chaque expert a son jeton (variable serveur EXPERT_TOKENS) ; chaque décision
// est tracée à son nom. Aucune contribution ne sert avant d'être validée ici.

type Decision = "valider" | "corriger" | "rejeter";

interface QueueItem {
  id: string;
  speaker_label: string | null;
  domain_id: string | null;
  domain_label: string;
  french_text: string | null;
  fon_text: string | null;
  contribution_mode: string | null;
  review_status: string;
  has_human_audio: boolean;
  created_at: string | null;
}

interface PastDecision {
  id: string;
  expert_name: string;
  decision: Decision;
  reason: string | null;
  fon_text_original: string | null;
  fon_text_corrected: string | null;
  created_at: string;
}

const TOKEN_KEY = "xoExpertToken";

function readToken(): string {
  try {
    return sessionStorage.getItem(TOKEN_KEY) ?? "";
  } catch {
    return "";
  }
}

const token = ref(readToken());
const tokenInput = ref("");
const showToken = ref(false);
const heroImage = "/game-assets/images/home-hero.png"; // liée en JS : Vite ne doit pas la résoudre
// Image de fond sous un voile indigo (liée en JS : Vite résoudrait un url() dans le CSS).
const backdropImage =
  "linear-gradient(160deg, rgb(22 26 61 / 0.92) 0%, rgb(35 42 99 / 0.78) 55%, rgb(224 89 42 / 0.45) 100%), url('/game-assets/images/home-hero.png')";
const expertName = ref("");
const loginError = ref("");
const loading = ref(false);

const items = ref<QueueItem[]>([]);
const current = ref(0);
const item = computed<QueueItem | null>(() => items.value[current.value] ?? null);
const pendingTotal = ref(0);

const correction = ref("");
const reason = ref("");
const formError = ref("");
const sending = ref(false);
const history = ref<PastDecision[]>([]);
const audioUrl = ref<string | null>(null);
const audioError = ref("");
const textarea = ref<HTMLTextAreaElement | null>(null);
const toast = ref("");
let toastTimer: ReturnType<typeof setTimeout> | null = null;

interface DomainRow {
  domain_id: string;
  label: string;
  phrases_available: number;
  contributions: number;
  validated: number;
  audio_hours: number;
  validated_audio_hours: number;
  behind: boolean;
}
const domainRows = ref<DomainRow[]>([]);

const decisionLabel: Record<Decision, string> = { valider: "Validé", corriger: "Corrigé puis validé", rejeter: "Rejeté" };

function say(message: string) {
  toast.value = message;
  if (toastTimer) clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (toast.value = ""), 2600);
}

async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", "X-Expert-Token": token.value, ...(init.headers ?? {}) },
  });
  if (response.status === 403) {
    logout(expertName.value ? "Ton jeton n'est plus accepté. Reconnecte-toi." : "Ce jeton n'est pas reconnu.");
    throw new Error("Accès refusé.");
  }
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const detail =
      typeof data === "object" && data !== null && "detail" in data
        ? String((data as { detail: unknown }).detail)
        : "Le serveur n'a pas pu traiter la demande.";
    throw new Error(detail);
  }
  return data as T;
}

async function login() {
  loginError.value = "";
  token.value = tokenInput.value.trim();
  if (!token.value) return;
  try {
    await loadQueue();
    try {
      sessionStorage.setItem(TOKEN_KEY, token.value);
    } catch {
      // stockage indisponible : la session dure le temps de la page
    }
    tokenInput.value = "";
  } catch (error) {
    if (!loginError.value) loginError.value = error instanceof Error ? error.message : "Connexion impossible.";
    token.value = "";
  }
}

function logout(message = "") {
  token.value = "";
  expertName.value = "";
  items.value = [];
  loginError.value = message;
  try {
    sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    // rien à effacer
  }
}

async function loadQueue() {
  loading.value = true;
  try {
    const me = await api<{ name: string; pending: number }>("/experts/api/me");
    expertName.value = me.name;
    pendingTotal.value = me.pending;
    const data = await api<{ items: QueueItem[] }>("/experts/api/queue?limit=50");
    items.value = data.items;
    current.value = 0;
    void loadStats();
    if (view.value === "suggestions") void loadSuggestions();
    try {
      domainRows.value = (await api<{ domains: DomainRow[] }>("/admin/api/domains")).domains;
    } catch {
      domainRows.value = []; // le tableau est secondaire : la file reste utilisable
    }
  } finally {
    loading.value = false;
  }
}

function revokeAudio() {
  if (audioUrl.value) URL.revokeObjectURL(audioUrl.value);
  audioUrl.value = null;
}

// À chaque contribution affichée : on prépare la correction, l'audio et l'historique.
watch(item, async (it) => {
  revokeAudio();
  audioError.value = "";
  formError.value = "";
  reason.value = "";
  history.value = [];
  correction.value = it?.fon_text ?? "";
  if (!it) return;
  if (it.has_human_audio) {
    try {
      const response = await fetch(`/experts/api/audio/${it.id}`, { headers: { "X-Expert-Token": token.value } });
      if (!response.ok) throw new Error();
      if (item.value?.id === it.id) audioUrl.value = URL.createObjectURL(await response.blob());
    } catch {
      audioError.value = "L'audio de cette contribution est introuvable.";
    }
  }
  try {
    const data = await api<{ decisions: PastDecision[] }>(`/experts/api/history/${it.id}`);
    if (item.value?.id === it.id) history.value = data.decisions;
  } catch {
    // l'historique est facultatif à l'affichage
  }
});

async function decide(decision: Decision) {
  const it = item.value;
  if (!it || sending.value) return;
  formError.value = "";
  const corrected = correction.value.normalize("NFC").trim();
  if (decision === "corriger" && (!corrected || corrected === (it.fon_text ?? "").trim())) {
    formError.value = "Modifie le texte en fon avant de choisir « Corriger ».";
    textarea.value?.focus();
    return;
  }
  if (decision === "rejeter" && !reason.value.trim()) {
    formError.value = "Indique en quelques mots pourquoi tu rejettes cette contribution.";
    return;
  }
  sending.value = true;
  try {
    await api("/experts/api/decision", {
      method: "POST",
      body: JSON.stringify({
        contribution_id: it.id,
        decision,
        reason: reason.value.trim() || null,
        fon_text_corrected: decision === "corriger" ? corrected : null,
      }),
    });
    say(`${decisionLabel[decision]} : décision enregistrée à ton nom.`);
    items.value = items.value.filter((x) => x.id !== it.id);
    pendingTotal.value = Math.max(0, pendingTotal.value - 1);
    if (current.value >= items.value.length) current.value = Math.max(0, items.value.length - 1);
  } catch (error) {
    formError.value = error instanceof Error ? error.message : "La décision n'a pas pu être enregistrée.";
  } finally {
    sending.value = false;
  }
}

function onFonKey(key: FonKey) {
  const el = textarea.value;
  const value = correction.value;
  const start = el?.selectionStart ?? value.length;
  const end = el?.selectionEnd ?? value.length;
  const result = applyFonKey(value, start, end, key);
  if (!result) return;
  correction.value = result.value;
  if (!el) return;
  requestAnimationFrame(() => {
    el.focus();
    el.setSelectionRange(result.cursor, result.cursor);
  });
}

function formatDate(iso: string | null): string {
  if (!iso) return "";
  return new Date(iso).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

function onKey(e: KeyboardEvent) {
  const tag = (e.target as HTMLElement | null)?.tagName;
  if (view.value !== "queue" || !item.value || tag === "TEXTAREA" || tag === "INPUT" || e.ctrlKey || e.metaKey || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k === "v") void decide("valider");
  else if (k === "c") {
    textarea.value?.focus();
    e.preventDefault();
  } else if (k === "r") void decide("rejeter");
}

// ----------------------------------------------------------- dashboard ---

type View = "overview" | "queue" | "suggestions" | "domains" | "team" | "export";
type IconName = InstanceType<typeof XoIcon>["$props"]["name"];

interface Stats {
  totals: {
    contributions: number;
    to_review: number;
    validated: number;
    rejected: number;
    withdrawn: number;
    contributors: number;
    audio_hours: number;
    validated_audio_hours: number;
    validation_rate: number | null;
    auto_rejected: number;
    suggestions_pending: number;
  };
  asr?: {
    pairs: number;
    hours: number;
    speakers: number;
    audio_only_validated: number;
    target_small_vocab_hours: number;
    target_open_hours: number;
    target_speakers: number;
  };
  by_status: Record<string, number>;
  received_daily: { date: string; recues?: number }[];
  decisions_daily: { date: string; valider?: number; corriger?: number; rejeter?: number }[];
  per_expert: { name: string; decisions: number }[];
  auto_reject_reasons: { reason: string; count: number }[];
  recent_decisions: {
    expert: string;
    decision: Decision;
    reason: string | null;
    domain_id: string | null;
    french_text: string | null;
    created_at: string | null;
  }[];
}

const VIEW_KEY = "xoExpertView";
function readView(): View {
  try {
    const v = sessionStorage.getItem(VIEW_KEY);
    if (v === "overview" || v === "queue" || v === "suggestions" || v === "domains" || v === "team" || v === "export") return v;
  } catch {
    // stockage indisponible : on démarre sur la vue d'ensemble
  }
  return "overview";
}

const systemLight = ref(window.matchMedia("(prefers-color-scheme: light)").matches);
const lightQuery = window.matchMedia("(prefers-color-scheme: light)");
const onSystemTheme = (e: MediaQueryListEvent) => (systemLight.value = e.matches);
const mode = computed(() => (themePref.value === "auto" ? (systemLight.value ? "light" : "dark") : themePref.value));
const view = ref<View>(readView());
const navOpen = ref(false);
const stats = ref<Stats | null>(null);
const statsError = ref("");
const exporting = ref(false);
const search = ref("");
const domainFilter = ref("");

const navEntries: { id: View; label: string; icon: IconName }[] = [
  { id: "overview", label: "Vue d'ensemble", icon: "home" },
  { id: "queue", label: "File de relecture", icon: "list" },
  { id: "suggestions", label: "Suggestions de mots", icon: "chat" },
  { id: "domains", label: "Domaines", icon: "building" },
  { id: "team", label: "Activité de l'équipe", icon: "people" },
  { id: "export", label: "Export du corpus", icon: "download" },
];
const themeOptions: { value: ThemePref; label: string; icon: IconName }[] = [
  { value: "light", label: "Thème clair", icon: "sun" },
  { value: "dark", label: "Thème sombre", icon: "moon" },
  { value: "auto", label: "Thème automatique", icon: "auto" },
];

const decisionTone: Record<Decision, string> = { valider: "ok", corriger: "info", rejeter: "bad" };
const STATUS_META: Record<string, { label: string; tone: string }> = {
  valide: { label: "Validées", tone: "ok" },
  a_valider: { label: "À valider", tone: "info" },
  en_relecture: { label: "En relecture", tone: "info" },
  unreviewed: { label: "Reçues", tone: "muted" },
  "self-reviewed": { label: "Reçues (auto-relues)", tone: "muted" },
  rejete_expert: { label: "Rejetées par un expert", tone: "bad" },
  rejete_auto: { label: "Rejetées automatiquement", tone: "warn" },
  retire: { label: "Retirées par l'auteur", tone: "warn" },
};
const REASON_LABELS: Record<string, string> = {
  trop_court: "Enregistrement trop court",
  trop_long: "Enregistrement trop long",
  silence: "Aucun son",
  trop_de_silence: "Trop de silence",
  trop_bas: "Voix trop basse",
  sature: "Son saturé",
  trop_de_bruit: "Trop de bruit",
  caracteres: "Caractères non autorisés",
  format: "Format illisible",
};
const reasonLabel = (key: string) => REASON_LABELS[key] ?? key;

const initials = computed(() => expertName.value.trim().slice(0, 2).toUpperCase() || "EX");
const currentTitle = computed(() => navEntries.find((e) => e.id === view.value)?.label ?? "");
const currentSubtitle = computed(() => {
  switch (view.value) {
    case "overview":
      return `Bonjour ${expertName.value}, voici l'état du corpus.`;
    case "queue":
      return `${pendingTotal.value} contribution${pendingTotal.value > 1 ? "s" : ""} en attente de ta relecture.`;
    case "suggestions":
      return "Mots et expressions proposés par les joueurs.";
    case "domains":
      return "Heures d'audio et phrases par domaine.";
    case "team":
      return "Qui relit, et pourquoi des enregistrements sont refusés.";
    default:
      return "Récupère les contributions validées.";
  }
});

function goTo(next: View) {
  view.value = next;
  navOpen.value = false;
  try {
    sessionStorage.setItem(VIEW_KEY, next);
  } catch {
    // la vue ne sera simplement pas mémorisée
  }
  document.querySelector(".xo-dash-content")?.scrollTo({ top: 0 });
}

async function loadStats() {
  try {
    stats.value = await api<Stats>("/experts/api/stats");
    statsError.value = "";
  } catch (error) {
    if (token.value) statsError.value = error instanceof Error ? error.message : "Statistiques indisponibles.";
  }
}

async function refreshAll() {
  try {
    await loadQueue();
  } catch {
    // l'erreur est déjà affichée par api()
  }
}

const pct = (part: number, total: number) => (total > 0 ? Math.round((part / total) * 100) : 0);

const kpis = computed(() => {
  const t = stats.value?.totals;
  if (!t) return [];
  return [
    { label: "À relire", value: t.to_review, hint: "dans la file", icon: "list" as IconName, tone: "info" },
    { label: "Validées", value: t.validated, hint: `${t.validated_audio_hours} h d'audio`, icon: "check" as IconName, tone: "ok" },
    {
      label: "Taux de validation",
      value: t.validation_rate === null ? "—" : `${t.validation_rate} %`,
      hint: `${t.rejected} rejetée${t.rejected > 1 ? "s" : ""} par un expert`,
      icon: "star" as IconName,
      tone: "accent",
    },
    { label: "Contributions", value: t.contributions, hint: `${t.audio_hours} h d'audio`, icon: "ear" as IconName, tone: "muted" },
    { label: "Contributeurs", value: t.contributors, hint: `${t.withdrawn} retrait${t.withdrawn > 1 ? "s" : ""}`, icon: "people" as IconName, tone: "muted" },
    { label: "Rejets automatiques", value: t.auto_rejected, hint: "audio ou texte refusé", icon: "close" as IconName, tone: "warn" },
  ];
});

const statusSegments = computed(() => {
  const by = stats.value?.by_status ?? {};
  const entries = Object.entries(by).filter(([, n]) => n > 0);
  const total = entries.reduce((sum, [, n]) => sum + n, 0);
  return entries
    .map(([key, count]) => ({
      key,
      count,
      pct: pct(count, total),
      label: STATUS_META[key]?.label ?? key,
      tone: STATUS_META[key]?.tone ?? "muted",
    }))
    .sort((a, b) => b.count - a.count);
});

const activity = computed(() => {
  const received = stats.value?.received_daily ?? [];
  const decided = stats.value?.decisions_daily ?? [];
  const days = received.map((r, i) => {
    const d = decided[i] ?? { date: r.date };
    return {
      date: r.date,
      recv: r.recues ?? 0,
      dec: (d.valider ?? 0) + (d.corriger ?? 0) + (d.rejeter ?? 0),
    };
  });
  const max = Math.max(1, ...days.map((d) => Math.max(d.recv, d.dec)));
  const niceMax = max <= 4 ? 4 : Math.ceil(max / 4) * 4;
  const top = 14;
  const bottom = 236;
  const scale = (n: number) => ((bottom - top) * n) / niceMax;
  const step = (996 - 40) / Math.max(1, days.length);
  const bars = days.map((d, i) => {
    const recvH = d.recv ? Math.max(3, scale(d.recv)) : 0;
    const decH = d.dec ? Math.max(3, scale(d.dec)) : 0;
    const date = new Date(`${d.date}T00:00:00`);
    return {
      date: d.date,
      x: 40 + i * step + (step - 42) / 2,
      recvH,
      decH,
      recvY: bottom - recvH,
      decY: bottom - decH,
      short: date.toLocaleDateString("fr-FR", { day: "numeric", month: "numeric" }),
      showLabel: i % 2 === 0,
      title: `${date.toLocaleDateString("fr-FR", { day: "numeric", month: "long" })} : ${d.recv} reçue(s), ${d.dec} décision(s)`,
    };
  });
  const grid = [0, 1, 2, 3, 4].map((n) => ({ y: bottom - ((bottom - top) * n) / 4, value: Math.round((niceMax * n) / 4) }));
  const total = days.reduce((s, d) => s + d.recv + d.dec, 0);
  return {
    bars,
    grid,
    hasData: total > 0,
    label: `Contributions reçues et décisions d'experts par jour sur 14 jours : ${days.reduce((s, d) => s + d.recv, 0)} reçues, ${days.reduce((s, d) => s + d.dec, 0)} décisions.`,
  };
});

const domainView = computed(() =>
  domainRows.value.map((d) => ({ ...d, pct: pct(d.validated, d.contributions) })),
);
const topDomains = computed(() =>
  [...domainView.value].sort((a, b) => b.contributions - a.contributions).slice(0, 6),
);
const domainName = (id: string | null) => domainRows.value.find((d) => d.domain_id === id)?.label ?? "Phrase libre";
const maxExpert = computed(() => Math.max(1, ...(stats.value?.per_expert.map((e) => e.decisions) ?? [1])));
const maxReason = computed(() => Math.max(1, ...(stats.value?.auto_reject_reasons.map((r) => r.count) ?? [1])));

const queueDomains = computed(() => {
  const seen = new Map<string, string>();
  for (const it of items.value) seen.set(it.domain_id ?? "", it.domain_label);
  return [...seen.entries()].map(([id, label]) => ({ id, label }));
});
const filteredItems = computed(() => {
  const q = search.value.trim().toLowerCase();
  return items.value.filter(
    (it) =>
      (!domainFilter.value || (it.domain_id ?? "") === domainFilter.value) &&
      (!q || [it.french_text, it.fon_text, it.speaker_label, it.domain_label].some((x) => (x ?? "").toLowerCase().includes(q))),
  );
});

function selectItem(id: string) {
  const index = items.value.findIndex((x) => x.id === id);
  if (index >= 0) current.value = index;
}

async function downloadCorpus() {
  exporting.value = true;
  try {
    const data = await api<{ count: number; items: unknown[] }>("/experts/api/export");
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `corpus-valide-${new Date().toISOString().slice(0, 10)}.json`;
    link.click();
    URL.revokeObjectURL(url);
    say(`${data.count} contribution${data.count > 1 ? "s" : ""} exportée${data.count > 1 ? "s" : ""}.`);
  } catch (error) {
    say(error instanceof Error ? error.message : "Export impossible.");
  } finally {
    exporting.value = false;
  }
}

// ------------------------------------------- DataTables, suggestions de mots ---

const esc = (value: unknown) =>
  String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
const badge = (tone: string, label: string) => `<span class="xd-badge" data-tone="${tone}">${esc(label)}</span>`;

const domainTableRows = computed(() => domainView.value.map((d) => ({ ...d })));
const domainColumns = [
  { title: "Domaine", data: "label", className: "dt-left" },
  { title: "Éléments", data: "phrases_available" },
  { title: "Reçues", data: "contributions" },
  { title: "Validées", data: "validated" },
  { title: "Audio (h)", data: "audio_hours", render: (v: number) => Number(v).toFixed(2) },
  { title: "Validé (h)", data: "validated_audio_hours", render: (v: number) => Number(v).toFixed(2) },
  {
    title: "Validation",
    data: "pct",
    render: (v: number, type: string) =>
      type === "display"
        ? `<div class="xd-meter" role="progressbar" aria-valuenow="${v}" aria-valuemin="0" aria-valuemax="100"><span style="width:${v}%"></span></div>`
        : v,
  },
  {
    title: "État",
    data: "behind",
    render: (v: boolean, type: string) => (type === "display" ? (v ? badge("warn", "En retard") : "") : v ? 1 : 0),
  },
];

const journalRows = computed(() =>
  (stats.value?.recent_decisions ?? []).map((r) => ({
    created_at: r.created_at ?? "",
    decision: r.decision,
    text: r.french_text ?? "Contribution",
    expert: r.expert,
    domain: domainName(r.domain_id),
    reason: r.reason ?? "",
  })),
);
const journalColumns = [
  { title: "Date", data: "created_at", render: (v: string, type: string) => (type === "display" ? esc(formatDate(v)) : v) },
  {
    title: "Décision",
    data: "decision",
    render: (v: Decision, type: string) => (type === "display" ? badge(decisionTone[v], decisionLabel[v]) : v),
  },
  { title: "Contribution", data: "text", render: (v: string, type: string) => (type === "display" ? esc(v) : v), className: "dt-left" },
  { title: "Expert", data: "expert", className: "dt-left" },
  { title: "Domaine", data: "domain", className: "dt-left" },
  { title: "Raison", data: "reason", render: (v: string, type: string) => (type === "display" ? esc(v) : v), className: "dt-left" },
];

interface Suggestion {
  id: string;
  domain_id: string;
  domain_label: string | null;
  kind: "mot" | "phrase";
  french_text: string;
  status: "a_valider" | "accepte" | "refuse";
  reason: string | null;
  reviewed_by: string | null;
  created_at: string | null;
}
const suggestions = ref<Suggestion[]>([]);
const suggestionStatus = ref("a_valider");
const suggestionError = ref("");
const refusing = ref<Suggestion | null>(null);
const refuseReason = ref("");
const suggestionStatusOptions = [
  { id: "a_valider", label: "À valider" },
  { id: "accepte", label: "Acceptées" },
  { id: "refuse", label: "Refusées" },
  { id: "all", label: "Toutes" },
];
const SUGGESTION_BADGE: Record<string, [string, string]> = {
  a_valider: ["info", "À valider"],
  accepte: ["ok", "Acceptée"],
  refuse: ["bad", "Refusée"],
};
const suggestionColumns = [
  { title: "Mot ou expression", data: "french_text", className: "dt-left", render: (v: string, type: string) => (type === "display" ? `<strong>${esc(v)}</strong>` : v) },
  { title: "Domaine", data: "domain_label", className: "dt-left", render: (v: string | null, type: string) => (type === "display" ? esc(v ?? "") : (v ?? "")) },
  { title: "Type", data: "kind", className: "dt-left" },
  { title: "Proposé le", data: "created_at", render: (v: string | null, type: string) => (type === "display" ? esc(formatDate(v)) : (v ?? "")) },
  {
    title: "Statut",
    data: "status",
    className: "dt-left",
    render: (v: string, type: string, row: Suggestion) => {
      if (type !== "display") return v;
      const [tone, label] = SUGGESTION_BADGE[v] ?? ["muted", v];
      return badge(tone, label) + (row.reason ? ` <small class="xd-muted">${esc(row.reason)}</small>` : "");
    },
  },
  {
    title: "Actions",
    data: null,
    orderable: false,
    searchable: false,
    render: (_: unknown, type: string, row: Suggestion) =>
      type === "display" && row.status === "a_valider"
        ? `<div class="xd-row-actions"><button type="button" class="xd-mini xd-mini--ok" data-action="accept" data-id="${esc(row.id)}">Accepter</button><button type="button" class="xd-mini xd-mini--bad" data-action="refuse" data-id="${esc(row.id)}">Refuser</button></div>`
        : "",
  },
];

async function loadSuggestions() {
  try {
    const data = await api<{ suggestions: Suggestion[] }>(`/experts/api/suggestions?status=${suggestionStatus.value}`);
    suggestions.value = data.suggestions;
    suggestionError.value = "";
  } catch (error) {
    if (token.value) suggestionError.value = error instanceof Error ? error.message : "Suggestions indisponibles.";
  }
}
watch(suggestionStatus, () => void loadSuggestions());
watch(view, (next) => {
  if (next === "suggestions") void loadSuggestions();
});

async function decideSuggestion(entry: Suggestion, decision: "accepter" | "refuser", reasonText?: string) {
  if (sending.value) return false;
  sending.value = true;
  suggestionError.value = "";
  try {
    await api(`/experts/api/suggestions/${entry.id}/decision`, {
      method: "POST",
      body: JSON.stringify({ decision, reason: reasonText ?? null }),
    });
    say(decision === "accepter" ? `« ${entry.french_text} » ajouté au domaine.` : "Suggestion refusée.");
    await Promise.all([loadSuggestions(), loadStats()]);
    return true;
  } catch (error) {
    suggestionError.value = error instanceof Error ? error.message : "La décision n'a pas pu être enregistrée.";
    return false;
  } finally {
    sending.value = false;
  }
}

function onSuggestionAction(action: string, id: string) {
  const entry = suggestions.value.find((x) => x.id === id);
  if (!entry) return;
  if (action === "accept") void decideSuggestion(entry, "accepter");
  else if (action === "refuse") {
    refuseReason.value = "";
    suggestionError.value = "";
    refusing.value = entry;
  }
}

async function confirmRefuse() {
  if (!refusing.value) return;
  if (!refuseReason.value.trim()) {
    suggestionError.value = "Indique la raison du refus.";
    return;
  }
  if (await decideSuggestion(refusing.value, "refuser", refuseReason.value.trim())) refusing.value = null;
}

onMounted(() => {
  window.addEventListener("keydown", onKey);
  lightQuery.addEventListener("change", onSystemTheme);
  if (token.value) void loadQueue().catch(() => undefined);
});
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKey);
  lightQuery.removeEventListener("change", onSystemTheme);
  revokeAudio();
});
</script>

<template>
  <div class="xo-exp" :class="{ 'xo-page': !expertName }">
    <!-- Connexion -->
    <div v-if="!expertName" class="xo-exp-stage">
      <div class="xo-exp-backdrop" :style="{ backgroundImage: backdropImage }" aria-hidden="true"></div>
      <section class="xo-exp-login-card" aria-labelledby="expert-login-title">
        <aside class="xo-exp-login-side">
          <XoLogo :size="56" />
          <h2>Relis la voix<br />de ceux qui parlent fon</h2>
          <ul>
            <li><XoIcon name="check" /> Chaque décision est tracée à ton nom</li>
            <li><XoIcon name="ear" /> Tu écoutes avant de valider ou corriger</li>
            <li><XoIcon name="lock" /> Rien n'est utilisé avant ta validation</li>
          </ul>
          <img class="xo-exp-login-art" :src="heroImage" alt="" />
        </aside>

        <div class="xo-exp-login-main">
          <span class="xo-exp-badge"><XoIcon name="lock" /> Accès réservé</span>
          <h1 id="expert-login-title" class="xo-exp-login-title">Espace experts</h1>
          <p class="xo-exp-login-lead">
            Entre le jeton que l'équipe t'a remis pour accéder à la file de relecture.
          </p>
          <form @submit.prevent="login">
            <label class="xo-exp-label" for="expert-token">Jeton d'expert</label>
            <div class="xo-exp-field">
              <input
                id="expert-token"
                v-model="tokenInput"
                class="xo-exp-input"
                :type="showToken ? 'text' : 'password'"
                autocomplete="current-password"
                placeholder="Colle ton jeton ici"
                spellcheck="false"
                :aria-invalid="loginError ? 'true' : undefined"
              />
              <button class="xo-exp-reveal" type="button" :aria-pressed="showToken" @click="showToken = !showToken">
                {{ showToken ? "Masquer" : "Afficher" }}
              </button>
            </div>
            <p v-if="loginError" class="xo-exp-error" role="alert">{{ loginError }}</p>
            <button class="xo-exp-submit" type="submit" :disabled="loading || !tokenInput.trim()">
              {{ loading ? "Connexion…" : "Se connecter" }}
            </button>
          </form>
          <p class="xo-exp-login-note">Pas de jeton ? Demande-le à la personne qui coordonne le projet.</p>
        </div>
      </section>
    </div>

    <!-- ===================== DASHBOARD ===================== -->
    <div v-else class="xo-dash" :class="{ 'is-nav-open': navOpen }" :data-mode="mode">
      <div class="xo-dash-scrim" aria-hidden="true" @click="navOpen = false"></div>

      <!-- Menu latéral -->
      <aside class="xo-dash-side" aria-label="Navigation principale">
        <div class="xo-dash-brand">
          <XoLogo :size="38" />
          <div>
            <strong>Le carnet des voix</strong>
            <small>Espace experts</small>
          </div>
        </div>

        <nav class="xo-dash-nav">
          <p class="xo-dash-nav-title">Pilotage</p>
          <button
            v-for="entry in navEntries"
            :key="entry.id"
            type="button"
            class="xo-dash-link"
            :class="{ 'is-active': view === entry.id }"
            :aria-current="view === entry.id ? 'page' : undefined"
            @click="goTo(entry.id)"
          >
            <XoIcon :name="entry.icon" />
            <span>{{ entry.label }}</span>
            <b v-if="entry.id === 'queue' && pendingTotal" class="xo-dash-pill">{{ pendingTotal }}</b>
            <b v-else-if="entry.id === 'suggestions' && stats?.totals.suggestions_pending" class="xo-dash-pill">{{ stats.totals.suggestions_pending }}</b>
          </button>
        </nav>

        <div class="xo-dash-side-foot">
          <div class="xo-dash-user">
            <span class="xo-dash-avatar" aria-hidden="true">{{ initials }}</span>
            <div>
              <strong>{{ expertName }}</strong>
              <small>Expert relecteur</small>
            </div>
          </div>
          <button class="xo-dash-link xo-dash-link--quiet" type="button" @click="logout()">
            <XoIcon name="back" /><span>Se déconnecter</span>
          </button>
        </div>
      </aside>

      <!-- Zone principale -->
      <div class="xo-dash-main">
        <header class="xo-dash-top">
          <button class="xo-dash-iconbtn xo-dash-burger" type="button" aria-label="Ouvrir le menu" @click="navOpen = true">
            <XoIcon name="menu" />
          </button>
          <div class="xo-dash-heading">
            <h1>{{ currentTitle }}</h1>
            <p>{{ currentSubtitle }}</p>
          </div>
          <div class="xo-dash-tools">
            <button class="xo-dash-iconbtn" type="button" :disabled="loading" aria-label="Actualiser les données" title="Actualiser" @click="refreshAll">
              <XoIcon name="redo" :class="{ 'is-spinning': loading }" />
            </button>
            <div class="xo-dash-theme" role="group" aria-label="Thème d'affichage">
              <button
                v-for="opt in themeOptions"
                :key="opt.value"
                type="button"
                :class="{ 'is-on': themePref === opt.value }"
                :aria-pressed="themePref === opt.value"
                :aria-label="opt.label"
                :title="opt.label"
                @click="setTheme(opt.value)"
              >
                <XoIcon :name="opt.icon" />
              </button>
            </div>
          </div>
        </header>

        <main class="xo-dash-content" tabindex="-1">
          <!-- ---------- Vue d'ensemble ---------- -->
          <template v-if="view === 'overview'">
            <p v-if="statsError" class="xo-dash-alert" role="alert">{{ statsError }}</p>

            <section class="xd-kpis" aria-label="Indicateurs clés">
              <article v-for="k in kpis" :key="k.label" class="xd-kpi" :data-tone="k.tone">
                <span class="xd-kpi-icon"><XoIcon :name="k.icon" /></span>
                <div>
                  <small>{{ k.label }}</small>
                  <strong>{{ k.value }}</strong>
                  <span class="xd-kpi-hint">{{ k.hint }}</span>
                </div>
              </article>
            </section>

            <div class="xo-dash-grid">
              <section class="xd-card xd-card--wide" aria-labelledby="chart-activity">
                <header class="xd-card-head">
                  <h2 id="chart-activity">Activité sur 14 jours</h2>
                  <ul class="xd-legend">
                    <li><i class="sw sw--recv"></i> Contributions reçues</li>
                    <li><i class="sw sw--dec"></i> Décisions d'experts</li>
                  </ul>
                </header>
                <p v-if="!activity.hasData" class="xd-empty">Pas encore d'activité sur cette période.</p>
                <svg v-else class="xd-chart" viewBox="0 0 1000 260" role="img" :aria-label="activity.label">
                  <g class="xd-chart-grid">
                    <template v-for="g in activity.grid" :key="g.y">
                      <line x1="40" x2="996" :y1="g.y" :y2="g.y" />
                      <text x="32" :y="g.y + 4" text-anchor="end">{{ g.value }}</text>
                    </template>
                  </g>
                  <g v-for="bar in activity.bars" :key="bar.date">
                    <rect class="bar-recv" :x="bar.x" :y="bar.recvY" width="20" :height="bar.recvH" rx="4"><title>{{ bar.title }}</title></rect>
                    <rect class="bar-dec" :x="bar.x + 22" :y="bar.decY" width="20" :height="bar.decH" rx="3"><title>{{ bar.title }}</title></rect>
                    <text v-if="bar.showLabel" class="xd-chart-x" :x="bar.x + 21" y="254" text-anchor="middle">{{ bar.short }}</text>
                  </g>
                </svg>
              </section>

              <section class="xd-card" aria-labelledby="chart-status">
                <header class="xd-card-head"><h2 id="chart-status">Répartition par statut</h2></header>
                <p v-if="!statusSegments.length" class="xd-empty">Aucune contribution pour le moment.</p>
                <template v-else>
                  <div class="xd-stack" role="img" :aria-label="statusSegments.map((s) => `${s.label} : ${s.count}`).join(', ')">
                    <span v-for="s in statusSegments" :key="s.key" :style="{ flexGrow: s.count }" :data-tone="s.tone"></span>
                  </div>
                  <ul class="xd-status-list">
                    <li v-for="s in statusSegments" :key="s.key">
                      <i class="sw" :data-tone="s.tone"></i>
                      <span>{{ s.label }}</span>
                      <b>{{ s.count }}</b>
                      <small>{{ s.pct }} %</small>
                    </li>
                  </ul>
                </template>
              </section>

              <section class="xd-card" aria-labelledby="chart-domains">
                <header class="xd-card-head">
                  <h2 id="chart-domains">Domaines</h2>
                  <button class="xd-link" type="button" @click="goTo('domains')">Tout voir</button>
                </header>
                <ul class="xd-bars">
                  <li v-for="d in topDomains" :key="d.domain_id">
                    <div class="xd-bars-row"><span>{{ d.label }}</span><b>{{ d.validated }}/{{ d.contributions }}</b></div>
                    <div class="xd-meter" role="progressbar" :aria-valuenow="d.pct" aria-valuemin="0" aria-valuemax="100" :aria-label="`Validées ${d.label}`">
                      <span :style="{ width: d.pct + '%' }"></span>
                    </div>
                  </li>
                </ul>
                <p v-if="!topDomains.length" class="xd-empty">Aucune donnée de domaine.</p>
              </section>

              <section class="xd-card xd-card--wide" aria-labelledby="recent-title">
                <header class="xd-card-head">
                  <h2 id="recent-title">Dernières décisions</h2>
                  <button class="xd-link" type="button" @click="goTo('team')">Activité de l'équipe</button>
                </header>
                <p v-if="!stats?.recent_decisions.length" class="xd-empty">Aucune décision enregistrée.</p>
                <ul v-else class="xd-feed">
                  <li v-for="(r, i) in stats.recent_decisions.slice(0, 6)" :key="i">
                    <span class="xd-badge" :data-tone="decisionTone[r.decision]">{{ decisionLabel[r.decision] }}</span>
                    <div>
                      <p>{{ r.french_text || "Contribution" }}</p>
                      <small>{{ r.expert }} · {{ domainName(r.domain_id) }} · {{ formatDate(r.created_at) }}</small>
                    </div>
                  </li>
                </ul>
              </section>
            </div>
          </template>

          <!-- ---------- File de relecture ---------- -->
          <div v-else-if="view === 'queue'" class="xd-review-layout">
            <section class="xd-card xd-queue" aria-label="File de relecture">
              <header class="xd-card-head">
                <h2>À relire <span class="xd-count">{{ filteredItems.length }}</span></h2>
              </header>
              <div class="xd-filters">
                <input v-model="search" class="xd-field" type="search" placeholder="Rechercher…" aria-label="Rechercher dans la file" />
                <Select2 v-model="domainFilter" :options="queueDomains" label="Filtrer par domaine" placeholder="Tous les domaines" allow-clear />
              </div>
              <p v-if="!filteredItems.length" class="xd-empty">{{ items.length ? "Aucun résultat pour ce filtre." : "Rien à relire pour le moment." }}</p>
              <ul class="xd-queue-list">
                <li v-for="it in filteredItems" :key="it.id">
                  <button type="button" :class="{ 'is-current': item?.id === it.id }" :aria-current="item?.id === it.id ? 'true' : undefined" @click="selectItem(it.id)">
                    <strong>{{ it.french_text || "Contribution orale" }}</strong>
                    <small>{{ it.domain_label }} · {{ it.speaker_label || "Anonyme" }}</small>
                    <small>{{ formatDate(it.created_at) }}</small>
                  </button>
                </li>
              </ul>
            </section>

            <section v-if="item" class="xd-card xd-review" aria-label="Relecture">
              <header class="xd-card-head">
                <h2>{{ item.domain_label }}</h2>
                <span class="xd-badge" data-tone="info">{{ item.has_human_audio ? "Avec audio" : "Sans audio" }}</span>
              </header>
              <blockquote class="xd-quote">{{ item.french_text }}</blockquote>

              <div class="xd-audio" role="group" aria-label="Audio">
                <audio v-if="audioUrl" :src="audioUrl" controls preload="metadata" aria-label="Écouter la contribution"></audio>
                <small v-else-if="audioError">{{ audioError }}</small>
                <small v-else-if="!item.has_human_audio">Pas d'audio pour cette contribution.</small>
                <small v-else>Chargement de l'audio…</small>
              </div>

              <h3 class="xd-label">Texte en fon du contributeur</h3>
              <p v-if="item.fon_text" class="xd-fontext xo-fon" lang="fon">{{ item.fon_text }}</p>
              <p v-else class="xd-muted">Contribution à l'oral seulement : aucun texte écrit.</p>

              <h3 class="xd-label"><label for="expert-correction">Correction (si besoin)</label></h3>
              <textarea id="expert-correction" ref="textarea" v-model="correction" class="xd-field xo-fon" lang="fon" rows="3" placeholder="Écris la version corrigée en fon…"></textarea>
              <FonKeyboard @key="onFonKey" />

              <h3 class="xd-label"><label for="expert-reason">Raison (obligatoire pour rejeter)</label></h3>
              <input id="expert-reason" v-model="reason" class="xd-field" type="text" maxlength="500" placeholder="Ex. : bruit de fond, phrase coupée, mauvais ton…" />

              <p v-if="formError" class="xo-dash-alert" role="alert">{{ formError }}</p>
              <div class="xd-actions" role="group" aria-label="Décision">
                <button class="xd-btn xd-btn--ok" type="button" :disabled="sending" @click="decide('valider')"><XoIcon name="check" /> Valider <kbd>V</kbd></button>
                <button class="xd-btn xd-btn--ghost" type="button" :disabled="sending" @click="decide('corriger')"><XoIcon name="pen" /> Corriger <kbd>C</kbd></button>
                <button class="xd-btn xd-btn--bad" type="button" :disabled="sending" @click="decide('rejeter')"><XoIcon name="close" /> Rejeter <kbd>R</kbd></button>
              </div>
            </section>
            <section v-else class="xd-card xd-review xd-review--empty" aria-label="Relecture">
              <XoIcon name="check" />
              <h2>Tout est relu</h2>
              <p class="xd-muted">La file est vide. Reviens plus tard ou actualise.</p>
            </section>

            <aside class="xd-card xd-history" aria-label="Historique">
              <header class="xd-card-head"><h2>Historique</h2></header>
              <p v-if="!history.length" class="xd-muted">Aucune décision encore sur cette contribution.</p>
              <ul class="xd-feed">
                <li v-for="d in history" :key="d.id">
                  <span class="xd-badge" :data-tone="decisionTone[d.decision]">{{ decisionLabel[d.decision] }}</span>
                  <div>
                    <p><strong>{{ d.expert_name }}</strong> · {{ formatDate(d.created_at) }}</p>
                    <p v-if="d.reason" class="xd-muted">{{ d.reason }}</p>
                    <p v-if="d.fon_text_corrected" class="xo-fon" lang="fon">{{ d.fon_text_original }} → {{ d.fon_text_corrected }}</p>
                  </div>
                </li>
              </ul>
              <p class="xd-muted xd-history-note">L'avis des joueurs « Gardiens » s'affichera ici quand la relecture par les joueurs sera en place.</p>
            </aside>
          </div>

          <!-- ---------- Suggestions de mots ---------- -->
          <section v-else-if="view === 'suggestions'" class="xd-card" aria-labelledby="sugg-title">
            <header class="xd-card-head">
              <h2 id="sugg-title">Mots et expressions proposés</h2>
              <div class="xd-sugg-filter">
                <Select2 v-model="suggestionStatus" :options="suggestionStatusOptions" label="Filtrer par statut" />
              </div>
            </header>
            <p v-if="suggestionError" class="xd-dash-alert" role="alert">{{ suggestionError }}</p>
            <p class="xd-muted xd-sugg-help">
              Accepter ajoute le mot au domaine : il est jouable tout de suite. Refuser garde ta raison, visible par le joueur.
            </p>
            <DataTable :rows="suggestions" :columns="suggestionColumns" :order="[[3, 'desc']]" label="Suggestions de mots" @action="onSuggestionAction" />
          </section>

          <!-- ---------- Domaines ---------- -->
          <section v-else-if="view === 'domains'" class="xd-card" aria-labelledby="domains-title">
            <header class="xd-card-head">
              <h2 id="domains-title">Avancement par domaine</h2>
              <span class="xd-muted">Un domaine « en retard » a moins de la moitié de la moyenne : bon candidat pour une mission bonus.</span>
            </header>
            <p v-if="!domainView.length" class="xd-empty">Aucune donnée de domaine.</p>
            <DataTable v-else :rows="domainTableRows" :columns="domainColumns" :order="[[2, 'desc']]" :page-length="25" label="Avancement par domaine" />
          </section>

          <!-- ---------- Équipe ---------- -->
          <div v-else-if="view === 'team'" class="xo-dash-grid">
            <section class="xd-card" aria-labelledby="team-title">
              <header class="xd-card-head"><h2 id="team-title">Décisions par expert</h2></header>
              <p v-if="!stats?.per_expert.length" class="xd-empty">Aucune décision enregistrée.</p>
              <ul class="xd-bars">
                <li v-for="e in stats?.per_expert ?? []" :key="e.name">
                  <div class="xd-bars-row"><span>{{ e.name }}</span><b>{{ e.decisions }}</b></div>
                  <div class="xd-meter"><span :style="{ width: Math.round((e.decisions / maxExpert) * 100) + '%' }"></span></div>
                </li>
              </ul>
            </section>
            <section class="xd-card" aria-labelledby="reasons-title">
              <header class="xd-card-head"><h2 id="reasons-title">Rejets automatiques</h2></header>
              <p v-if="!stats?.auto_reject_reasons.length" class="xd-empty">Aucun rejet automatique enregistré.</p>
              <ul class="xd-bars">
                <li v-for="r in stats?.auto_reject_reasons ?? []" :key="r.reason">
                  <div class="xd-bars-row"><span>{{ reasonLabel(r.reason) }}</span><b>{{ r.count }}</b></div>
                  <div class="xd-meter" data-tone="warn"><span :style="{ width: Math.round((r.count / maxReason) * 100) + '%' }"></span></div>
                </li>
              </ul>
            </section>
            <section class="xd-card xd-card--wide" aria-labelledby="feed-title">
              <header class="xd-card-head"><h2 id="feed-title">Journal des décisions</h2></header>
              <p v-if="!stats?.recent_decisions.length" class="xd-empty">Aucune décision enregistrée.</p>
              <DataTable v-else :rows="journalRows" :columns="journalColumns" :order="[[0, 'desc']]" label="Journal des décisions" />
            </section>
          </div>

          <!-- ---------- Export ---------- -->
          <section v-else-if="view === 'export'" class="xd-card xd-export" aria-labelledby="export-title">
            <header class="xd-card-head"><h2 id="export-title">Exporter le corpus validé</h2></header>
            <p>Seules les contributions au statut <b>Validé</b> sont exportées, avec le texte corrigé par l'expert quand il existe. Les contributions retirées par leur auteur n'en font jamais partie.</p>
            <ul class="xd-export-facts">
              <li><strong>{{ stats?.totals.validated ?? 0 }}</strong><span>contributions validées</span></li>
              <li><strong>{{ stats?.totals.validated_audio_hours ?? 0 }}</strong><span>heures d'audio validées</span></li>
            </ul>
            <div v-if="stats?.asr" class="xd-asr" aria-labelledby="asr-title">
              <h3 id="asr-title">Préparation de la reconnaissance vocale</h3>
              <ul class="xd-export-facts">
                <li><strong>{{ stats.asr.pairs }}</strong><span>couples voix + texte validés</span></li>
                <li><strong>{{ stats.asr.hours }}</strong><span>heures utilisables</span></li>
                <li><strong>{{ stats.asr.speakers }}</strong><span>voix différentes</span></li>
                <li><strong>{{ stats.asr.audio_only_validated }}</strong><span>validés sans texte (inutilisables pour l'instant)</span></li>
              </ul>
              <label>Petit vocabulaire : {{ stats.asr.hours }} / {{ stats.asr.target_small_vocab_hours }} h
                <progress :value="Math.min(stats.asr.hours, stats.asr.target_small_vocab_hours)" :max="stats.asr.target_small_vocab_hours"></progress></label>
              <label>Reconnaissance libre : {{ stats.asr.hours }} / {{ stats.asr.target_open_hours }} h
                <progress :value="Math.min(stats.asr.hours, stats.asr.target_open_hours)" :max="stats.asr.target_open_hours"></progress></label>
              <p class="xd-muted">Objectifs indicatifs, non mesurés sur ce projet : à ajuster avec les linguistes. Seuls les couples avec un texte en fon validé servent à entraîner un modèle.</p>
            </div>
            <button class="xd-btn xd-btn--primary" type="button" :disabled="exporting" @click="downloadCorpus">
              <XoIcon name="download" /> {{ exporting ? "Préparation…" : "Télécharger le corpus (JSON)" }}
            </button>
            <p class="xd-muted">Les fichiers audio se copient avec le script <code>export_corpus.py</code> sur le serveur.</p>
          </section>
        </main>
      </div>

      <div v-if="refusing" class="xd-modal" role="dialog" aria-modal="true" aria-labelledby="refuse-title" @keydown.esc="refusing = null">
        <div class="xd-modal-box">
          <h2 id="refuse-title">Refuser « {{ refusing.french_text }} »</h2>
          <label class="xd-label" for="refuse-reason">Raison (visible par le joueur)</label>
          <input id="refuse-reason" v-model="refuseReason" class="xd-field" type="text" maxlength="300" placeholder="Ex. : trop vague, déjà couvert, orthographe…" @keydown.enter="confirmRefuse" />
          <p v-if="suggestionError" class="xd-dash-alert" role="alert">{{ suggestionError }}</p>
          <div class="xd-actions">
            <button class="xd-btn xd-btn--bad" type="button" :disabled="sending" @click="confirmRefuse">Refuser</button>
            <button class="xd-btn xd-btn--ghost" type="button" @click="refusing = null">Annuler</button>
          </div>
        </div>
      </div>

      <p v-if="toast" class="xd-toast" role="status">{{ toast }}</p>
    </div>
  </div>
</template>

<style scoped>
/* ---- Connexion ---- */
.xo-exp-stage {
  position: relative;
  display: grid;
  place-items: center;
  min-height: calc(100vh - 80px);
  padding: 24px 0;
}
.xo-exp-backdrop {
  position: fixed;
  inset: 0;
  z-index: 0;
  background-position: center;
  background-size: cover;
  background-repeat: no-repeat;
  filter: saturate(1.1);
}
.xo-exp-backdrop::after {
  content: "";
  position: absolute;
  inset: 0;
  backdrop-filter: blur(7px);
}
.xo-exp-login-card {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: 1fr 1.05fr;
  width: min(900px, 100%);
  overflow: hidden;
  border: 2px solid #0b0d22;
  border-radius: 28px;
  background: #f6ecd6;
  color: #161a3d;
  box-shadow: 0 10px 0 #0b0d22, 0 30px 60px rgb(0 0 0 / 0.45);
}
.xo-exp-login-side {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 32px 28px;
  background: #232a63;
  color: #f6ecd6;
}
.xo-exp-login-card .xo-exp-login-side h2 {
  color: #f6ecd6;
  text-shadow: none;
  margin: 4px 0 0;
  font-family: "Dela Gothic One", "Noto Sans", sans-serif;
  font-size: 1.5rem;
  line-height: 1.2;
  font-weight: 400;
}
.xo-exp-login-side ul {
  display: grid;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
  color: #d9d3e8;
  font-size: 0.95rem;
}
.xo-exp-login-side li {
  display: flex;
  gap: 10px;
  align-items: center;
}
.xo-exp-login-side li svg {
  flex: none;
  width: 20px;
  height: 20px;
  color: #f5b82e;
}
.xo-exp-login-art {
  width: 100%;
  margin-top: auto;
  border: 2px solid #0b0d22;
  border-radius: 18px;
  box-shadow: 0 5px 0 #0b0d22;
}
.xo-exp-login-main {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 10px;
  padding: 36px 32px;
}
.xo-exp-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  align-self: flex-start;
  padding: 4px 12px;
  border-radius: 999px;
  background: #f5b82e;
  color: #161a3d;
  font-size: 0.78rem;
  font-weight: 800;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}
.xo-exp-badge svg {
  width: 14px;
  height: 14px;
}
.xo-exp-login-card .xo-exp-login-title {
  color: #161a3d;
  text-shadow: none;
  margin: 4px 0 0;
  font-family: "Dela Gothic One", "Noto Sans", sans-serif;
  font-size: 2rem;
  font-weight: 400;
  line-height: 1.1;
}
.xo-exp-login-lead {
  margin: 0 0 8px;
  color: #4a4e78;
}
.xo-exp-login-main form {
  display: grid;
  gap: 10px;
}
.xo-exp-label {
  font-weight: 800;
  font-size: 0.9rem;
}
.xo-exp-field {
  position: relative;
}
.xo-exp-field .xo-exp-input {
  padding-right: 96px;
}
.xo-exp-reveal {
  position: absolute;
  top: 50%;
  right: 8px;
  transform: translateY(-50%);
  padding: 6px 12px;
  border: 0;
  border-radius: 999px;
  background: #232a63;
  color: #f6ecd6;
  font: inherit;
  font-size: 0.8rem;
  font-weight: 700;
  cursor: pointer;
}
.xo-exp-reveal:focus-visible,
.xo-exp-submit:focus-visible {
  outline: 3px solid #f5b82e;
  outline-offset: 2px;
}
.xo-exp-submit {
  min-height: 52px;
  border: 2px solid #0b0d22;
  border-radius: 999px;
  background: #e0592a;
  color: #fff;
  font: inherit;
  font-size: 1.05rem;
  font-weight: 800;
  box-shadow: 0 5px 0 #0b0d22;
  cursor: pointer;
  transition: transform 0.12s, box-shadow 0.12s;
}
.xo-exp-submit:hover:not(:disabled) {
  transform: translateY(2px);
  box-shadow: 0 3px 0 #0b0d22;
}
.xo-exp-submit:disabled {
  background: #b9b6d3;
  color: #4a4e78;
  box-shadow: 0 5px 0 #8c89ad;
  cursor: not-allowed;
}
.xo-exp-login-note {
  margin: 4px 0 0;
  color: #4a4e78;
  font-size: 0.85rem;
}
.xo-exp-login-main .xo-exp-error {
  color: #9a3412;
}
@media (max-width: 720px) {
  .xo-exp-login-card {
    grid-template-columns: 1fr;
  }
  .xo-exp-login-art {
    display: none;
  }
  .xo-exp-login-side {
    padding: 22px;
  }
  .xo-exp-login-main {
    padding: 24px 22px 28px;
  }
}
.xo-exp-input {
  width: 100%;
  min-height: 48px;
  padding: 8px 14px;
  border: 2px solid #3a4290;
  border-radius: 14px;
  background: #fffdf7;
  color: #161a3d;
  font: inherit;
}
.xo-exp-input:focus-visible {
  outline: 3px solid #f5b82e;
  outline-offset: 2px;
}
.xo-exp-error {
  margin: 0;
  color: #ffb4a0;
  font-weight: 700;
}

/* ================= Dashboard ================= */
.xo-dash {
  --d-bg: #0e1130;
  --d-side: #12163b;
  --d-surface: #191e4a;
  --d-surface-2: #212859;
  --d-border: #2e3780;
  --d-text: #f6ecd6;
  --d-muted: #b9b6d3;
  --d-accent: #f5b82e;
  --d-accent-ink: #161a3d;
  --d-primary: #e0592a;
  --d-ok: #4ade80;
  --d-info: #7aa2ff;
  --d-warn: #f5b82e;
  --d-bad: #ff7a6b;
  --d-shadow: 0 1px 0 rgb(255 255 255 / 0.04) inset, 0 8px 24px rgb(0 0 0 / 0.28);
  position: fixed;
  inset: 0;
  z-index: 10;
  display: grid;
  grid-template-columns: 264px minmax(0, 1fr);
  background: var(--d-bg);
  color: var(--d-text);
  font-family: "Noto Sans", system-ui, sans-serif;
  font-size: 15px;
}
.xo-dash[data-mode="light"] {
  --d-bg: #f3eddf;
  --d-side: #fffdf7;
  --d-surface: #fffdf7;
  --d-surface-2: #f6efdf;
  --d-border: #e2d8bf;
  --d-text: #161a3d;
  --d-muted: #5b5f86;
  --d-accent: #e0592a;
  --d-accent-ink: #ffffff;
  --d-primary: #e0592a;
  --d-ok: #15803d;
  --d-info: #2f52c9;
  --d-warn: #b45309;
  --d-bad: #c2321f;
  --d-shadow: 0 1px 2px rgb(22 26 61 / 0.06), 0 8px 24px rgb(22 26 61 / 0.07);
}
.xo-dash *,
.xo-dash *::before,
.xo-dash *::after {
  box-sizing: border-box;
}
.xo-dash button {
  font: inherit;
  color: inherit;
}
.xo-dash :focus-visible {
  outline: 3px solid var(--d-accent);
  outline-offset: 2px;
  box-shadow: none;
}

/* Menu latéral */
.xo-dash-side {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 20px 14px;
  overflow-y: auto;
  border-right: 1px solid var(--d-border);
  background: var(--d-side);
}
.xo-dash-brand {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 8px;
}
.xo-dash-brand strong {
  display: block;
  font-size: 0.98rem;
  line-height: 1.2;
}
.xo-dash-brand small {
  color: var(--d-muted);
  font-size: 0.78rem;
}
.xo-dash-nav {
  display: grid;
  gap: 4px;
}
.xo-dash-nav-title {
  margin: 0 10px 6px;
  color: var(--d-muted);
  font-size: 0.7rem;
  font-weight: 800;
  letter-spacing: 0.1em;
  text-transform: uppercase;
}
.xo-dash-link {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  min-height: 44px;
  padding: 8px 12px;
  border: 0;
  border-radius: 12px;
  background: transparent;
  color: var(--d-muted);
  font-weight: 600;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}
.xo-dash-link svg {
  flex: none;
  width: 20px;
  height: 20px;
}
.xo-dash-link:hover {
  background: var(--d-surface-2);
  color: var(--d-text);
}
.xo-dash-link.is-active {
  background: var(--d-accent);
  color: var(--d-accent-ink);
  font-weight: 800;
}
.xo-dash-pill {
  margin-left: auto;
  min-width: 26px;
  padding: 1px 8px;
  border-radius: 999px;
  background: var(--d-primary);
  color: #fff;
  font-size: 0.75rem;
  text-align: center;
}
.xo-dash-side-foot {
  display: grid;
  gap: 8px;
  margin-top: auto;
  padding-top: 14px;
  border-top: 1px solid var(--d-border);
}
.xo-dash-user {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 4px 8px;
}
.xo-dash-user strong {
  display: block;
  line-height: 1.2;
}
.xo-dash-user small {
  color: var(--d-muted);
}
.xo-dash-avatar {
  display: grid;
  place-items: center;
  width: 38px;
  height: 38px;
  border-radius: 50%;
  background: var(--d-primary);
  color: #fff;
  font-size: 0.85rem;
  font-weight: 800;
}

/* Barre du haut */
.xo-dash-main {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}
.xo-dash-top {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 28px;
  border-bottom: 1px solid var(--d-border);
  background: var(--d-bg);
}
.xo-dash-heading {
  min-width: 0;
  flex: 1;
}
.xo-dash-heading h1 {
  margin: 0;
  font-family: "Dela Gothic One", "Noto Sans", sans-serif;
  font-size: 1.45rem;
  font-weight: 400;
  line-height: 1.15;
  color: var(--d-text);
  text-shadow: none;
  text-transform: none;
}
.xo-dash-heading p {
  margin: 2px 0 0;
  color: var(--d-muted);
  font-size: 0.88rem;
}
.xo-dash-tools {
  display: flex;
  align-items: center;
  gap: 10px;
}
.xo-dash-iconbtn {
  display: grid;
  place-items: center;
  width: 40px;
  height: 40px;
  border: 1px solid var(--d-border);
  border-radius: 12px;
  background: var(--d-surface);
  cursor: pointer;
}
.xo-dash-iconbtn svg {
  width: 20px;
  height: 20px;
}
.xo-dash-iconbtn:disabled {
  opacity: 0.6;
  cursor: wait;
}
.xo-dash-burger {
  display: none;
}
.is-spinning {
  animation: xd-spin 0.9s linear infinite;
}
@keyframes xd-spin {
  to {
    transform: rotate(360deg);
  }
}
.xo-dash-theme {
  display: inline-flex;
  padding: 3px;
  border: 1px solid var(--d-border);
  border-radius: 12px;
  background: var(--d-surface);
}
.xo-dash-theme button {
  display: grid;
  place-items: center;
  width: 34px;
  height: 32px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--d-muted);
  cursor: pointer;
}
.xo-dash-theme button svg {
  width: 18px;
  height: 18px;
}
.xo-dash-theme button.is-on {
  background: var(--d-accent);
  color: var(--d-accent-ink);
}

/* Contenu : c'est LUI qui défile */
.xo-dash-content {
  flex: 1;
  min-height: 0;
  padding: 24px 28px 40px;
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scroll-behavior: smooth;
  outline: none;
}

/* Cartes et KPI */
.xd-card {
  min-width: 0;
  padding: 20px;
  border: 1px solid var(--d-border);
  border-radius: 18px;
  background: var(--d-surface);
  box-shadow: var(--d-shadow);
}
.xd-card-head {
  padding: 0;
  border: 0;
  background: transparent;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
  margin-bottom: 14px;
}
.xd-card-head h2 {
  margin: 0;
  font-size: 1.02rem;
  font-weight: 800;
  color: var(--d-text);
}
.xd-count {
  margin-left: 6px;
  padding: 1px 9px;
  border-radius: 999px;
  background: var(--d-surface-2);
  color: var(--d-muted);
  font-size: 0.8rem;
}
.xd-asr { display: grid; gap: 8px; margin: 14px 0; }
.xd-asr h3 { margin: 0; font-size: 1rem; }
.xd-asr progress { width: 100%; height: 10px; display: block; }
.xd-kpis {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}
.xd-kpi {
  --tone: var(--d-muted);
  display: flex;
  gap: 14px;
  align-items: center;
  padding: 16px;
  border: 1px solid var(--d-border);
  border-radius: 18px;
  background: var(--d-surface);
  box-shadow: var(--d-shadow);
}
.xd-kpi[data-tone="ok"] { --tone: var(--d-ok); }
.xd-kpi[data-tone="info"] { --tone: var(--d-info); }
.xd-kpi[data-tone="warn"] { --tone: var(--d-warn); }
.xd-kpi[data-tone="accent"] { --tone: var(--d-primary); }
.xd-kpi-icon {
  display: grid;
  flex: none;
  place-items: center;
  width: 46px;
  height: 46px;
  border-radius: 14px;
  background: color-mix(in srgb, var(--tone) 18%, transparent);
  color: var(--tone);
}
.xd-kpi-icon svg {
  width: 24px;
  height: 24px;
}
.xd-kpi small {
  display: block;
  color: var(--d-muted);
  font-size: 0.8rem;
  font-weight: 600;
}
.xd-kpi strong {
  display: block;
  font-size: 1.75rem;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}
.xd-kpi-hint {
  color: var(--d-muted);
  font-size: 0.78rem;
}
.xo-dash-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}
.xd-card--wide {
  grid-column: 1 / -1;
}

/* Graphiques */
.xd-chart {
  display: block;
  width: 100%;
  height: auto;
  max-height: 300px;
}
.xd-chart-grid line {
  stroke: var(--d-border);
  stroke-dasharray: 3 4;
}
.xd-chart text {
  fill: var(--d-muted);
  font-size: 12px;
}
.bar-recv { fill: var(--d-info); }
.bar-dec { fill: var(--d-accent); }
.xd-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
  margin: 0;
  padding: 0;
  list-style: none;
  color: var(--d-muted);
  font-size: 0.82rem;
}
.sw {
  display: inline-block;
  width: 10px;
  height: 10px;
  margin-right: 6px;
  border-radius: 3px;
  background: var(--d-muted);
}
.sw--recv { background: var(--d-info); }
.sw--dec { background: var(--d-accent); }
.sw[data-tone="ok"], .xd-stack span[data-tone="ok"] { background: var(--d-ok); }
.sw[data-tone="info"], .xd-stack span[data-tone="info"] { background: var(--d-info); }
.sw[data-tone="warn"], .xd-stack span[data-tone="warn"] { background: var(--d-warn); }
.sw[data-tone="bad"], .xd-stack span[data-tone="bad"] { background: var(--d-bad); }
.sw[data-tone="muted"], .xd-stack span[data-tone="muted"] { background: var(--d-muted); }
.xd-stack {
  display: flex;
  gap: 3px;
  height: 16px;
  margin-bottom: 16px;
  overflow: hidden;
  border-radius: 999px;
}
.xd-stack span {
  min-width: 6px;
}
.xd-status-list {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.xd-status-list li {
  display: flex;
  align-items: center;
}
.xd-status-list li span {
  flex: 1;
}
.xd-status-list small {
  width: 52px;
  color: var(--d-muted);
  text-align: right;
}
.xd-bars {
  display: grid;
  gap: 14px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.xd-bars-row {
  display: flex;
  justify-content: space-between;
  margin-bottom: 6px;
  font-size: 0.9rem;
}
.xd-bars-row b {
  font-variant-numeric: tabular-nums;
}
.xd-meter {
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--d-surface-2);
}
.xd-meter span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: var(--d-ok);
  transition: width 0.4s ease;
}
.xd-meter[data-tone="warn"] span {
  background: var(--d-warn);
}

/* Listes, badges, tableau */
.xd-feed {
  display: grid;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.xd-feed li {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  padding: 10px 4px;
  border-bottom: 1px solid var(--d-border);
}
.xd-feed li:last-child {
  border-bottom: 0;
}
.xd-feed p {
  margin: 0;
  overflow-wrap: anywhere;
}
.xd-feed small {
  color: var(--d-muted);
}
.xd-badge {
  --tone: var(--d-muted);
  display: inline-block;
  flex: none;
  padding: 2px 10px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--tone) 18%, transparent);
  color: var(--tone);
  font-size: 0.74rem;
  font-weight: 800;
  white-space: nowrap;
}
.xd-badge[data-tone="ok"] { --tone: var(--d-ok); }
.xd-badge[data-tone="info"] { --tone: var(--d-info); }
.xd-badge[data-tone="warn"] { --tone: var(--d-warn); }
.xd-badge[data-tone="bad"] { --tone: var(--d-bad); }
.xd-link {
  padding: 4px 0;
  border: 0;
  background: none;
  color: var(--d-info);
  font-size: 0.85rem;
  font-weight: 700;
  cursor: pointer;
}
.xd-link:hover {
  text-decoration: underline;
}
.xd-empty,
.xd-muted {
  margin: 0;
  color: var(--d-muted);
}
.xd-empty {
  padding: 18px 0;
  text-align: center;
}
.xd-table-wrap {
  overflow-x: auto;
}
.xd-table {
  width: 100%;
  min-width: 720px;
  border-collapse: collapse;
}
.xd-table th,
.xd-table td {
  padding: 12px 10px;
  border-bottom: 1px solid var(--d-border);
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.xd-table thead th {
  color: var(--d-muted);
  font-size: 0.75rem;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}
.xd-table th:first-child {
  text-align: left;
}
.xd-table tbody th {
  font-weight: 700;
}
.xd-table .xd-col-bar {
  width: 180px;
  text-align: left;
}
.xd-table tbody tr:hover {
  background: var(--d-surface-2);
}

/* Relecture */
.xd-review-layout {
  display: grid;
  grid-template-columns: minmax(250px, 320px) minmax(0, 1fr) minmax(230px, 300px);
  gap: 18px;
  align-items: start;
}
.xd-queue,
.xd-history {
  position: sticky;
  top: 0;
  max-height: calc(100vh - 150px);
  overflow-y: auto;
}
.xd-filters {
  display: grid;
  gap: 8px;
  margin-bottom: 12px;
}
.xd-field {
  width: 100%;
  min-height: 42px;
  padding: 8px 12px;
  border: 1px solid var(--d-border);
  border-radius: 12px;
  background: var(--d-bg);
  color: var(--d-text);
  font: inherit;
}
textarea.xd-field {
  resize: vertical;
}
.xd-queue-list {
  display: grid;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.xd-queue-list button {
  display: grid;
  gap: 2px;
  width: 100%;
  padding: 10px 12px;
  border: 1px solid transparent;
  border-radius: 12px;
  background: var(--d-surface-2);
  text-align: left;
  cursor: pointer;
}
.xd-queue-list button strong {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  font-size: 0.92rem;
}
.xd-queue-list button small {
  color: var(--d-muted);
}
.xd-queue-list button.is-current {
  border-color: var(--d-accent);
  background: color-mix(in srgb, var(--d-accent) 14%, var(--d-surface-2));
}
.xd-quote {
  margin: 0 0 14px;
  padding: 14px 16px;
  border-left: 4px solid var(--d-accent);
  border-radius: 4px 12px 12px 4px;
  background: var(--d-surface-2);
  font-size: 1.15rem;
  font-weight: 600;
}
.xd-audio {
  margin-bottom: 14px;
}
.xd-audio audio {
  width: 100%;
}
.xd-label {
  margin: 16px 0 6px;
  color: var(--d-muted);
  font-size: 0.8rem;
  font-weight: 800;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}
.xd-fontext {
  margin: 0;
  padding: 12px 14px;
  border: 1px solid var(--d-border);
  border-radius: 12px;
  background: var(--d-bg);
  font-size: 1.1rem;
}
.xd-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 18px;
}
.xd-btn {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-height: 46px;
  padding: 8px 18px;
  border: 1px solid transparent;
  border-radius: 12px;
  font-weight: 800;
  cursor: pointer;
  transition: filter 0.15s, transform 0.1s;
}
.xd-btn svg {
  width: 18px;
  height: 18px;
}
.xd-btn:hover:not(:disabled) {
  filter: brightness(1.08);
}
.xd-btn:active:not(:disabled) {
  transform: translateY(1px);
}
.xd-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.xd-btn kbd {
  padding: 0 6px;
  border-radius: 6px;
  background: rgb(0 0 0 / 0.18);
  font-size: 0.72rem;
}
.xd-btn--ok { background: var(--d-ok); color: #06210f; }
.xd-btn--bad { background: transparent; border-color: var(--d-bad); color: var(--d-bad); }
.xd-btn--ghost { background: var(--d-surface-2); border-color: var(--d-border); }
.xd-btn--primary { background: var(--d-primary); color: #fff; }
.xo-dash[data-mode="light"] .xd-btn--ok { color: #fff; }
.xd-review--empty {
  display: grid;
  justify-items: center;
  gap: 6px;
  padding: 60px 20px;
  text-align: center;
}
.xd-review--empty svg {
  width: 44px;
  height: 44px;
  color: var(--d-ok);
}
.xd-review--empty h2 {
  margin: 0;
}
.xd-history-note {
  margin-top: 14px;
  font-size: 0.82rem;
}
.xd-export p {
  max-width: 62ch;
}
.xd-export-facts {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin: 18px 0;
  padding: 0;
  list-style: none;
}
.xd-export-facts li {
  min-width: 180px;
  padding: 14px 18px;
  border: 1px solid var(--d-border);
  border-radius: 14px;
  background: var(--d-surface-2);
}
.xd-export-facts strong {
  display: block;
  font-size: 1.8rem;
}
.xd-export-facts span {
  color: var(--d-muted);
  font-size: 0.85rem;
}
.xo-dash-alert {
  margin: 0 0 14px;
  padding: 10px 14px;
  border: 1px solid var(--d-bad);
  border-radius: 12px;
  background: color-mix(in srgb, var(--d-bad) 12%, transparent);
  color: var(--d-bad);
  font-weight: 700;
}
.xd-toast {
  position: fixed;
  right: 20px;
  bottom: 20px;
  z-index: 30;
  max-width: min(420px, calc(100vw - 40px));
  margin: 0;
  padding: 12px 18px;
  border-radius: 14px;
  background: var(--d-accent);
  color: var(--d-accent-ink);
  font-weight: 800;
  box-shadow: 0 10px 30px rgb(0 0 0 / 0.35);
}
.xo-dash-scrim {
  display: none;
}

/* Tablette et mobile */
@media (max-width: 1180px) {
  .xd-review-layout {
    grid-template-columns: minmax(230px, 300px) minmax(0, 1fr);
  }
  .xd-history {
    position: static;
    grid-column: 1 / -1;
    max-height: none;
  }
}
@media (max-width: 860px) {
  .xo-dash {
    grid-template-columns: minmax(0, 1fr);
  }
  .xo-dash-side {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 20;
    width: min(290px, 84vw);
    transform: translateX(-102%);
    transition: transform 0.22s ease;
  }
  .xo-dash.is-nav-open .xo-dash-side {
    transform: none;
    box-shadow: 0 0 60px rgb(0 0 0 / 0.5);
  }
  .xo-dash.is-nav-open .xo-dash-scrim {
    position: fixed;
    inset: 0;
    z-index: 15;
    display: block;
    background: rgb(5 6 20 / 0.55);
  }
  .xo-dash-burger {
    display: grid;
  }
  .xo-dash-top {
    padding: 12px 16px;
  }
  .xo-dash-heading p {
    display: none;
  }
  .xo-dash-content {
    padding: 16px 16px 32px;
  }
  .xo-dash-grid,
  .xd-review-layout {
    grid-template-columns: minmax(0, 1fr);
  }
  .xd-queue {
    position: static;
    max-height: 320px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .xo-dash *,
  .xo-dash *::before {
    animation: none !important;
    transition: none !important;
    scroll-behavior: auto !important;
  }
}
</style>

<!-- Styles non « scoped » : les éléments générés par DataTables et Select2 n'ont pas l'attribut de portée. -->
<style>
/* ---- DataTables et Select2 aux couleurs du thème ---- */
.xd-datatable {
  --dt-row-hover: 0, 0, 0;
  color: var(--d-text);
}
.xd-datatable .dt-container {
  color: var(--d-text);
}
.xd-datatable table.dataTable {
  width: 100%;
  border-collapse: collapse;
  color: var(--d-text);
}
.xd-datatable table.dataTable thead th,
.xd-datatable table.dataTable thead td {
  padding: 12px 10px;
  border-bottom: 1px solid var(--d-border);
  color: var(--d-muted);
  font-size: 0.75rem;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  text-align: right;
  background: transparent;
}
.xd-datatable table.dataTable thead th.dt-left,
.xd-datatable table.dataTable thead th:first-child {
  text-align: left;
}
.xd-datatable table.dataTable tbody td,
.xd-datatable table.dataTable tbody th {
  padding: 11px 10px;
  border-top: 1px solid var(--d-border);
  background: transparent;
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.xd-datatable table.dataTable tbody td.dt-left,
.xd-datatable table.dataTable tbody td:first-child {
  text-align: left;
}
.xd-datatable table.dataTable tbody td,
.xd-datatable table.dataTable tbody th {
  box-shadow: none !important;
}
.xd-datatable table.dataTable thead th.dt-left,
.xd-datatable table.dataTable thead th.dt-left .dt-column-title {
  text-align: left;
}
.xd-datatable table.dataTable tbody tr:hover > * {
  background: var(--d-surface-2);
  box-shadow: none;
}
.xd-datatable table.dataTable.display tbody tr > .dt-type-numeric,
.xd-datatable table.dataTable tbody tr > .sorting_1 {
  background: transparent;
}
.xd-datatable table.dataTable thead > tr > th.dt-orderable-asc:hover,
.xd-datatable table.dataTable thead > tr > th.dt-orderable-desc:hover {
  outline: none;
  color: var(--d-text);
}
.xd-datatable table.dataTable thead .dt-column-order::before,
.xd-datatable table.dataTable thead .dt-column-order::after {
  color: var(--d-muted);
}
.xd-datatable table.dataTable td .xd-meter {
  min-width: 90px;
}
.xd-datatable .dt-search input,
.xd-datatable .dt-length select {
  min-height: 38px;
  padding: 6px 12px;
  border: 1px solid var(--d-border);
  border-radius: 10px;
  background: var(--d-bg);
  color: var(--d-text);
  font: inherit;
}
.xd-datatable .dt-search,
.xd-datatable .dt-length,
.xd-datatable .dt-info {
  color: var(--d-muted);
  font-size: 0.88rem;
}
.xd-datatable .dt-layout-row {
  margin: 8px 0;
}
.xd-datatable .dt-paging .dt-paging-button {
  min-width: 34px;
  margin: 0 2px;
  padding: 4px 10px;
  border: 1px solid transparent !important;
  border-radius: 10px;
  background: transparent !important;
  color: var(--d-text) !important;
}
.xd-datatable .dt-paging .dt-paging-button:hover:not(.disabled) {
  border-color: var(--d-border) !important;
  background: var(--d-surface-2) !important;
  color: var(--d-text) !important;
}
.xd-datatable .dt-paging .dt-paging-button.current {
  border-color: var(--d-accent) !important;
  background: var(--d-accent) !important;
  color: var(--d-accent-ink) !important;
  font-weight: 800;
}
.xd-datatable .dt-paging .dt-paging-button.disabled {
  opacity: 0.4;
}
.xd-row-actions {
  display: inline-flex;
  gap: 6px;
}
.xd-mini {
  padding: 5px 12px;
  border: 1px solid var(--d-border);
  border-radius: 999px;
  background: var(--d-surface-2);
  font: inherit;
  font-size: 0.8rem;
  font-weight: 800;
  cursor: pointer;
}
.xd-mini--ok {
  border-color: var(--d-ok);
  color: var(--d-ok);
}
.xd-mini--bad {
  border-color: var(--d-bad);
  color: var(--d-bad);
}
.xd-mini:hover {
  filter: brightness(1.15);
}
.xd-sugg-filter {
  width: min(240px, 100%);
}
.xd-sugg-help {
  margin: 0 0 12px;
}
.xd-modal {
  position: fixed;
  inset: 0;
  z-index: 40;
  display: grid;
  place-items: center;
  padding: 16px;
  background: rgb(5 6 20 / 0.6);
}
.xd-modal-box {
  display: grid;
  gap: 10px;
  width: min(460px, 100%);
  padding: 22px;
  border: 1px solid var(--d-border);
  border-radius: 18px;
  background: var(--d-surface);
  box-shadow: 0 20px 60px rgb(0 0 0 / 0.5);
}
.xd-modal-box h2 {
  margin: 0;
  font-size: 1.05rem;
  color: var(--d-text);
}

/* Badges et jauges dans les cellules DataTables (HTML généré) */
.xo-dash .xd-badge {
  --tone: var(--d-muted);
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--tone) 18%, transparent);
  color: var(--tone);
  font-size: 0.74rem;
  font-weight: 800;
  white-space: nowrap;
}
.xo-dash .xd-badge[data-tone="ok"] { --tone: var(--d-ok); }
.xo-dash .xd-badge[data-tone="info"] { --tone: var(--d-info); }
.xo-dash .xd-badge[data-tone="warn"] { --tone: var(--d-warn); }
.xo-dash .xd-badge[data-tone="bad"] { --tone: var(--d-bad); }
.xo-dash .xd-datatable .xd-meter {
  height: 8px;
  overflow: hidden;
  border-radius: 999px;
  background: var(--d-surface-2);
  box-shadow: inset 0 0 0 1px var(--d-border);
}
.xo-dash .xd-datatable .xd-meter span {
  display: block;
  height: 100%;
  border-radius: 999px;
  background: var(--d-ok);
}

/* Select2 */
.xo-dash .select2-container {
  width: 100% !important;
}
.xo-dash .select2-container--default .select2-selection--single {
  display: flex;
  align-items: center;
  height: 42px;
  border: 1px solid var(--d-border);
  border-radius: 12px;
  background: var(--d-bg);
}
.xo-dash .select2-container--default .select2-selection--single .select2-selection__rendered {
  flex: 1;
  padding: 0 38px 0 12px;
  color: var(--d-text);
  line-height: 40px;
}
.xo-dash .select2-container--default .select2-selection--single .select2-selection__placeholder {
  color: var(--d-muted);
}
.xo-dash .select2-container--default .select2-selection--single .select2-selection__arrow {
  top: 0;
  right: 8px;
  height: 40px;
}
.xo-dash .select2-container--default .select2-selection--single .select2-selection__arrow b {
  border-color: var(--d-muted) transparent transparent;
}
.xo-dash .select2-container--default .select2-selection--single .select2-selection__clear {
  margin-right: 6px;
  color: var(--d-muted);
}
.xo-dash .select2-container--default.select2-container--focus .select2-selection--single,
.xo-dash .select2-container--default.select2-container--open .select2-selection--single {
  border-color: var(--d-accent);
}
.xo-dash .select2-dropdown {
  overflow: hidden;
  border: 1px solid var(--d-border);
  border-radius: 12px;
  background: var(--d-surface);
  color: var(--d-text);
  box-shadow: 0 14px 40px rgb(0 0 0 / 0.35);
}
.xo-dash .select2-container--default .select2-search--dropdown .select2-search__field {
  border: 1px solid var(--d-border);
  border-radius: 8px;
  background: var(--d-bg);
  color: var(--d-text);
}
.xo-dash .select2-container--default .select2-results__option {
  padding: 8px 12px;
  color: var(--d-text);
}
.xo-dash .select2-container--default .select2-results__option--highlighted[aria-selected],
.xo-dash .select2-container--default .select2-results__option--highlighted.select2-results__option--selectable {
  background: var(--d-accent);
  color: var(--d-accent-ink);
}
.xo-dash .select2-container--default .select2-results__option--selected:not(.select2-results__option--highlighted),
.xo-dash .select2-container--default .select2-results__option[aria-selected="true"]:not(.select2-results__option--highlighted) {
  background: var(--d-surface-2);
  color: var(--d-text);
}
</style>
