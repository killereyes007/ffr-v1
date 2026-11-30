<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import FonKeyboard from "./FonKeyboard.vue";
import { applyFonKey, type FonKey } from "./fonInput";
import XoIcon from "./XoIcon.vue";
import XoLogo from "./XoLogo.vue";

// Espace experts : file de relecture réelle. Accès : <url du jeu>#/experts
// Chaque expert a son jeton (variable serveur EXPERT_TOKENS) ; chaque décision
// est tracée à son nom. Aucune contribution ne sert avant d'être validée ici.

type Decision = "valider" | "corriger" | "rejeter";

interface QueueItem {
  id: string;
  speaker_label: string | null;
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
  if (!item.value || tag === "TEXTAREA" || tag === "INPUT" || e.ctrlKey || e.metaKey || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k === "v") void decide("valider");
  else if (k === "c") {
    textarea.value?.focus();
    e.preventDefault();
  } else if (k === "r") void decide("rejeter");
}

onMounted(() => {
  window.addEventListener("keydown", onKey);
  if (token.value) void loadQueue().catch(() => undefined);
});
onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKey);
  revokeAudio();
});
</script>

<template>
  <div class="xo-page xo-exp">
    <div class="xo-zigzag" aria-hidden="true"></div>
    <div v-if="expertName" class="xo-exp-head">
      <XoLogo :size="44" />
      <div>
        <h1 class="xo-title xo-exp-h1">Espace experts</h1>
        <p v-if="expertName" class="xo-exp-sub">
          {{ expertName }} · {{ pendingTotal }} à relire
          <button class="xo-exp-logout" type="button" @click="logout()">Se déconnecter</button>
        </p>
      </div>
    </div>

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

    <main v-else class="xo-exp-grid">
      <!-- Colonne 1 : file de relecture -->
      <nav class="xo-exp-col" aria-label="File de relecture">
        <h2 class="xo-exp-h2">File</h2>
        <p v-if="!items.length" class="xo-exp-help">Rien à relire pour le moment.</p>
        <ul class="xo-exp-queue">
          <li v-for="(it, idx) in items" :key="it.id">
            <button
              type="button"
              :class="{ 'is-current': idx === current }"
              :aria-current="idx === current ? 'true' : undefined"
              @click="current = idx"
            >
              <strong>{{ it.speaker_label || "Anonyme" }}</strong>
              <small>{{ it.domain_label }} · {{ formatDate(it.created_at) }}</small>
              <span class="xo-status" data-status="expert">À valider</span>
            </button>
          </li>
        </ul>
        <button class="xo-btn xo-btn--secondary" type="button" :disabled="loading" @click="loadQueue">
          <XoIcon name="redo" /> Actualiser
        </button>
      </nav>

      <!-- Colonne 2 : relecture -->
      <section v-if="item" class="xo-exp-col xo-exp-review" aria-label="Relecture">
        <h2 class="xo-exp-h2">{{ item.domain_label }}</h2>
        <p class="xo-exp-french">{{ item.french_text }}</p>

        <div class="xo-exp-audio" role="group" aria-label="Audio">
          <audio v-if="audioUrl" :src="audioUrl" controls preload="metadata" aria-label="Écouter la contribution"></audio>
          <small v-else-if="audioError">{{ audioError }}</small>
          <small v-else-if="!item.has_human_audio">Pas d'audio pour cette contribution.</small>
          <small v-else>Chargement de l'audio…</small>
        </div>

        <h3 class="xo-exp-h3">Texte en fon du contributeur</h3>
        <p v-if="item.fon_text" class="xo-exp-french xo-fon" lang="fon">{{ item.fon_text }}</p>
        <p v-else class="xo-exp-help">Contribution à l'oral seulement : aucun texte écrit.</p>

        <h3 class="xo-exp-h3"><label for="expert-correction">Correction (si besoin)</label></h3>
        <textarea
          id="expert-correction"
          ref="textarea"
          v-model="correction"
          class="xo-fon xo-exp-textarea"
          lang="fon"
          rows="3"
          placeholder="Écris la version corrigée en fon…"
        ></textarea>
        <FonKeyboard @key="onFonKey" />

        <h3 class="xo-exp-h3"><label for="expert-reason">Raison (obligatoire pour rejeter)</label></h3>
        <input id="expert-reason" v-model="reason" class="xo-exp-input" type="text" maxlength="500" placeholder="Ex. : bruit de fond, phrase coupée, mauvais ton…" />

        <p v-if="formError" class="xo-exp-error" role="alert">{{ formError }}</p>
        <div class="xo-exp-actions" role="group" aria-label="Décision">
          <button class="xo-btn" type="button" :disabled="sending" @click="decide('valider')"><XoIcon name="check" /> Valider <kbd>V</kbd></button>
          <button class="xo-btn xo-btn--secondary" type="button" :disabled="sending" @click="decide('corriger')"><XoIcon name="pen" /> Corriger <kbd>C</kbd></button>
          <button class="xo-btn xo-btn--secondary xo-exp-reject" type="button" :disabled="sending" @click="decide('rejeter')"><XoIcon name="close" /> Rejeter <kbd>R</kbd></button>
        </div>
      </section>
      <section v-else class="xo-exp-col xo-exp-review" aria-label="Relecture">
        <h2 class="xo-exp-h2">Tout est relu</h2>
        <p class="xo-exp-help">La file est vide. Reviens plus tard ou appuie sur « Actualiser ».</p>
      </section>

      <!-- Colonne 3 : trace des décisions -->
      <aside class="xo-exp-col" aria-label="Historique">
        <h2 class="xo-exp-h2">Historique</h2>
        <p v-if="!history.length" class="xo-exp-help">Aucune décision encore sur cette contribution.</p>
        <ul class="xo-exp-avis">
          <li v-for="d in history" :key="d.id" class="xo-sticker" style="--xo-tilt: 0deg">
            <strong>{{ d.expert_name }}</strong>
            <span>{{ decisionLabel[d.decision] }} · {{ formatDate(d.created_at) }}</span>
            <p v-if="d.reason">{{ d.reason }}</p>
            <p v-if="d.fon_text_corrected" class="xo-fon" lang="fon">{{ d.fon_text_original }} → {{ d.fon_text_corrected }}</p>
          </li>
        </ul>
        <p class="xo-exp-help">
          L'avis des joueurs « Gardiens » s'affichera ici quand la relecture par les joueurs sera en place.
        </p>
      </aside>
    </main>

    <section v-if="expertName && domainRows.length" class="xo-exp-col xo-exp-domains" aria-label="Domaines">
      <h2 class="xo-exp-h2">Domaines</h2>
      <p class="xo-exp-help">Heures d'audio reçues et validées. Un domaine « en retard » a moins de la moitié de la moyenne : bon candidat pour une mission bonus.</p>
      <table class="xo-exp-table">
        <thead>
          <tr><th>Domaine</th><th>Phrases</th><th>Reçues</th><th>Validées</th><th>Audio (h)</th><th>Validé (h)</th><th></th></tr>
        </thead>
        <tbody>
          <tr v-for="d in domainRows" :key="d.domain_id">
            <th scope="row">{{ d.label }}</th>
            <td>{{ d.phrases_available }}</td>
            <td>{{ d.contributions }}</td>
            <td>{{ d.validated }}</td>
            <td>{{ d.audio_hours.toFixed(2) }}</td>
            <td>{{ d.validated_audio_hours.toFixed(2) }}</td>
            <td><span v-if="d.behind" class="xo-status" data-status="relecture">En retard</span></td>
          </tr>
        </tbody>
      </table>
    </section>

    <p v-if="toast" class="xo-exp-toast" role="status">{{ toast }}</p>
    <div class="xo-zigzag" aria-hidden="true"></div>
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
.xo-exp-logout {
  margin-left: 8px;
  padding: 2px 10px;
  border: 1px solid currentColor;
  border-radius: 999px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}
.xo-exp-review audio {
  width: 100%;
}
.xo-exp-domains { margin-top: 24px; overflow-x: auto; }
.xo-exp-table { width: 100%; border-collapse: collapse; font-size: 0.92rem; }
.xo-exp-table th, .xo-exp-table td { padding: 8px 10px; text-align: right; border-bottom: 1px solid currentColor; }
.xo-exp-table th[scope="row"], .xo-exp-table thead th:first-child { text-align: left; }
</style>
