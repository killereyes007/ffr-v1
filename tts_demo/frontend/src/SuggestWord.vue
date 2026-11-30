<script setup lang="ts">
import { onMounted, ref } from "vue";
import { fetchMySuggestions, suggestWord, type MySuggestion } from "./playerApi";

// « Proposer un mot » : le joueur ajoute un mot ou une expression en français à
// un domaine. Un expert relit la proposition avant qu'elle entre dans le jeu.
const props = defineProps<{ domains: { id: string; label: string }[]; initialDomain?: string }>();
const emit = defineEmits<{ (e: "close"): void; (e: "sent", points: number): void }>();

const POINTS = 2;
const domainId = ref(props.initialDomain || props.domains[0]?.id || "");
const kind = ref<"mot" | "phrase">("mot");
const text = ref("");
const sending = ref(false);
const message = ref("");
const messageState = ref<"info" | "success" | "error">("info");
const mine = ref<MySuggestion[]>([]);

const STATUS: Record<MySuggestion["status"], string> = {
  a_valider: "En attente de relecture",
  accepte: "Ajouté au jeu !",
  refuse: "Refusé",
};

async function load() {
  try {
    mine.value = await fetchMySuggestions();
  } catch {
    mine.value = []; // la liste est facultative : l'envoi reste possible
  }
}

async function send() {
  if (!text.value.trim() || sending.value) return;
  sending.value = true;
  message.value = "";
  try {
    await suggestWord(domainId.value, kind.value, text.value.trim());
    messageState.value = "success";
    message.value = "Merci ! Un expert va relire ta proposition.";
    text.value = "";
    emit("sent", POINTS);
    await load();
  } catch (error) {
    messageState.value = "error";
    message.value = error instanceof Error ? error.message : "Envoi impossible, réessaie.";
  } finally {
    sending.value = false;
  }
}

const domainLabel = (id: string) => props.domains.find((d) => d.id === id)?.label ?? id;
onMounted(load);
</script>

<template>
  <section class="xo-suggest card" aria-labelledby="suggest-title">
    <button class="history-toggle" type="button" @click="emit('close')"><span aria-hidden="true">←</span> Retour</button>
    <span class="xo-kicker xo-kicker--dark">Participer</span>
    <h2 id="suggest-title">Propose un mot</h2>
    <p class="xo-suggest-lead">Il manque un mot ou une expression ? Écris-le en français : un expert le relit, puis il rejoint le jeu.</p>

    <form @submit.prevent="send">
      <label class="prompt-label" for="suggest-domain">Domaine</label>
      <select id="suggest-domain" v-model="domainId" class="xo-suggest-field">
        <option v-for="d in domains" :key="d.id" :value="d.id">{{ d.label }}</option>
      </select>

      <fieldset class="xo-suggest-kind">
        <legend class="prompt-label">Type</legend>
        <label><input v-model="kind" type="radio" value="mot" /> Mot ou expression</label>
        <label><input v-model="kind" type="radio" value="phrase" /> Phrase</label>
      </fieldset>

      <label class="prompt-label" for="suggest-text">En français</label>
      <input
        id="suggest-text"
        v-model="text"
        class="xo-suggest-field"
        type="text"
        maxlength="160"
        autocomplete="off"
        :placeholder="kind === 'mot' ? 'Ex. : la calebasse' : 'Ex. : Le marché ouvre à sept heures.'"
      />
      <p v-if="message" class="status" :data-state="messageState" role="status">{{ message }}</p>
      <button class="button" type="submit" :disabled="!text.trim() || sending">
        {{ sending ? "Envoi…" : `Proposer · +${POINTS} points` }}
      </button>
    </form>

    <template v-if="mine.length">
      <h3 class="xo-play-h2">Mes propositions</h3>
      <ul class="xo-suggest-list">
        <li v-for="s in mine" :key="s.id" :data-status="s.status">
          <strong>{{ s.french_text }}</strong>
          <small>{{ domainLabel(s.domain_id) }} · {{ STATUS[s.status] }}<template v-if="s.reason"> : {{ s.reason }}</template></small>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.xo-suggest-lead {
  margin: 4px 0 12px;
}
.xo-suggest form {
  display: grid;
  gap: 8px;
}
.xo-suggest-field {
  width: 100%;
  min-height: 48px;
  padding: 8px 12px;
  border: 2px solid #161a3d;
  border-radius: 14px;
  background: #fffdf7;
  color: #161a3d;
  font: inherit;
}
.xo-suggest-kind {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 18px;
  margin: 0;
  padding: 0;
  border: 0;
}
.xo-suggest-kind legend {
  padding: 0;
  margin-bottom: 4px;
}
.xo-suggest-list {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.xo-suggest-list li {
  display: grid;
  padding: 10px 12px;
  border: 2px solid #161a3d;
  border-radius: 14px;
  background: #d9d3e8;
  color: #161a3d;
}
.xo-suggest-list li[data-status="accepte"] {
  background: #bfe8c9;
}
.xo-suggest-list li[data-status="refuse"] {
  background: #f3c9bf;
}
</style>
