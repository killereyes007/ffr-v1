<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import FonKeyboard from "./FonKeyboard.vue";
import { applyFonKey, type FonKey } from "./fonInput";
import {
  fetchTranscribeAudio,
  fetchTranscribeItem,
  submitTranscription,
  type TranscribeItem,
} from "./playerApi";

// Mission « Écris ce que tu entends » : le joueur écoute l'enregistrement d'un
// autre joueur (sans texte) et l'écrit avec le clavier fon. Son écrit part à un
// expert : il n'entre jamais directement dans le corpus.
const emit = defineEmits<{ (e: "close"): void; (e: "done", points: number): void }>();

const POINTS = 5;
const item = ref<TranscribeItem | null>(null);
const audioUrl = ref<string | null>(null);
const text = ref("");
const state = ref<"loading" | "ready" | "empty" | "error">("loading");
const message = ref("");
const sending = ref(false);
const seen: string[] = [];
const audioEl = ref<HTMLAudioElement | null>(null);

function releaseAudio() {
  if (audioUrl.value) URL.revokeObjectURL(audioUrl.value);
  audioUrl.value = null;
}

async function loadNext() {
  state.value = "loading";
  message.value = "";
  text.value = "";
  releaseAudio();
  try {
    item.value = await fetchTranscribeItem(seen);
    if (!item.value) {
      state.value = "empty";
      return;
    }
    seen.push(item.value.id);
    audioUrl.value = await fetchTranscribeAudio(item.value.id);
    state.value = "ready";
  } catch (error) {
    state.value = "error";
    message.value = error instanceof Error ? error.message : "Impossible de charger un enregistrement.";
  }
}

function onKey(key: FonKey) {
  const end = text.value.length;
  const result = applyFonKey(text.value, end, end, key);
  if (result) text.value = result.value;
}

function listen() {
  void audioEl.value?.play();
}

async function send() {
  if (!item.value || !text.value.trim() || sending.value) return;
  sending.value = true;
  message.value = "";
  try {
    await submitTranscription(item.value.id, text.value.trim());
    emit("done", POINTS);
    await loadNext();
  } catch (error) {
    message.value = error instanceof Error ? error.message : "Envoi impossible, réessaie.";
  } finally {
    sending.value = false;
  }
}

onMounted(loadNext);
onBeforeUnmount(releaseAudio);
</script>

<template>
  <section class="xo-transcribe card" aria-live="polite">
    <button class="history-toggle" type="button" @click="emit('close')"><span aria-hidden="true">←</span> Retour</button>
    <span class="xo-kicker xo-kicker--dark">Mission · Écrire</span>
    <h2>Écris ce que tu entends</h2>

    <p v-if="state === 'loading'">Recherche d'un enregistrement…</p>
    <p v-else-if="state === 'empty'">Rien à écrire pour le moment. Reviens plus tard, ou enregistre une phrase !</p>
    <p v-else-if="state === 'error'" class="status-error">{{ message }}</p>

    <template v-if="state === 'ready' && item">
      <p v-if="item.french_text" class="xo-transcribe-fr">Phrase dite : « {{ item.french_text }} »</p>
      <audio ref="audioEl" :src="audioUrl ?? undefined" controls preload="auto"></audio>
      <label class="prompt-label" for="transcribe-fon">Ce que tu entends, en fon</label>
      <textarea id="transcribe-fon" v-model="text" rows="3" maxlength="500" inputmode="none" lang="fon"></textarea>
      <FonKeyboard can-listen @key="onKey" @listen="listen" />
      <p v-if="message" class="status-error" role="alert">{{ message }}</p>
      <div class="xo-write-actions">
        <button class="button" type="button" :disabled="!text.trim() || sending" @click="send">
          Envoyer · +{{ POINTS }} points
        </button>
        <button class="button button-secondary" type="button" :disabled="sending" @click="loadNext">Passer</button>
      </div>
      <p class="xo-hud-next">Un expert relira ton écrit avant qu'il soit utilisé.</p>
    </template>
  </section>
</template>
