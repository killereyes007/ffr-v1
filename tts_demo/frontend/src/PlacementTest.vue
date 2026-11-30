<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import FonKeyboard from "./FonKeyboard.vue";
import { applyFonKey, type FonKey } from "./fonInput";
import {
  fetchPlacementSteps,
  hasServerAccount,
  submitPlacement,
  type PlacementPrompt,
  type PlacementResult,
  type PlacementStep,
} from "./playerApi";

// Test de placement en 5 étapes (Écoute, Voix, Lecture, Écrit, Tons).
// Une étape est notée par le jeu quand des phrases validées par un locuteur
// existent (Écoute : choix de la traduction ; Écrit : dictée). Sinon, elle repose
// sur l'auto-évaluation du joueur, et le test le dit clairement. Aucun contenu en
// fon n'est inventé ici : il vient des locuteurs via l'espace admin.
const emit = defineEmits<{
  (e: "done", mode: "audio_text" | "audio_only"): void;
  (e: "skip"): void;
}>();

const steps = ref<PlacementStep[]>([]);
const index = ref(0);
const results = ref<Record<string, boolean>>({});
const state = ref<"loading" | "step" | "result" | "error">("loading");
const message = ref("");
const result = ref<PlacementResult | null>(null);
const saving = ref(false);

const step = computed(() => steps.value[index.value]);
const progress = computed(() => Math.round((index.value / Math.max(1, steps.value.length)) * 100));

// --- notation objective, quand les phrases existent ---
const choiceAnswer = ref("");
const typed = ref("");
const checked = ref<boolean | null>(null);
const prompt = computed<PlacementPrompt | null>(() => {
  const s = step.value;
  if (!s) return null;
  if (s.id === "ecoute") return s.prompts.find((p) => p.french_text && p.audio_file) ?? null;
  if (s.id === "ecrit") return s.prompts.find((p) => p.expected_fon) ?? null;
  return null;
});
const objective = computed(() => {
  const s = step.value;
  if (!s || !prompt.value) return false;
  if (s.id === "ecoute") return s.prompts.filter((p) => p.french_text).length >= 3;
  return s.id === "ecrit";
});
const choices = computed(() => {
  const s = step.value;
  if (!s || s.id !== "ecoute" || !prompt.value) return [];
  const others = s.prompts.filter((p) => p.id !== prompt.value?.id && p.french_text).slice(0, 2);
  return [prompt.value, ...others]
    .map((p) => p.french_text as string)
    .sort(() => Math.random() - 0.5);
});
const audioUrl = computed(() => (prompt.value?.audio_file ? `/game-assets/placement/${prompt.value.audio_file}` : null));

function normalize(text: string): string {
  return text.normalize("NFC").toLowerCase().replace(/[\s.,;:!?'’"-]+/g, " ").trim();
}

function onKey(key: FonKey) {
  const end = typed.value.length;
  const out = applyFonKey(typed.value, end, end, key);
  if (out) typed.value = out.value;
}

function answer(ok: boolean) {
  const s = step.value;
  if (!s) return;
  results.value[s.id] = ok;
  choiceAnswer.value = "";
  typed.value = "";
  checked.value = null;
  if (index.value + 1 < steps.value.length) {
    index.value += 1;
    return;
  }
  void finish();
}

function checkChoice(label: string) {
  choiceAnswer.value = label;
  checked.value = label === prompt.value?.french_text;
}

function checkTyped() {
  checked.value = normalize(typed.value) === normalize(prompt.value?.expected_fon ?? "\u0000");
}

async function finish() {
  saving.value = true;
  message.value = "";
  try {
    if (hasServerAccount()) {
      result.value = await submitPlacement(results.value);
    } else {
      const writingOk = ["lecture", "ecrit", "tons"].every((id) => results.value[id] === true);
      result.value = {
        recommended_mode: writingOk ? "voix_ecrit" : "voix_seule",
        passed_steps: Object.values(results.value).filter(Boolean).length,
      };
    }
    state.value = "result";
  } catch (error) {
    // 409 : test déjà fait récemment ; on garde le résultat local sans bloquer le joueur
    message.value = error instanceof Error ? error.message : "Le résultat n'a pas pu être enregistré.";
    const writingOk = ["lecture", "ecrit", "tons"].every((id) => results.value[id] === true);
    result.value = {
      recommended_mode: writingOk ? "voix_ecrit" : "voix_seule",
      passed_steps: Object.values(results.value).filter(Boolean).length,
    };
    state.value = "result";
  } finally {
    saving.value = false;
  }
}

onMounted(async () => {
  try {
    steps.value = await fetchPlacementSteps();
    state.value = steps.value.length ? "step" : "error";
    if (!steps.value.length) message.value = "Le test n'est pas disponible pour le moment.";
  } catch {
    state.value = "error";
    message.value = "Le test n'est pas disponible pour le moment.";
  }
});
</script>

<template>
  <section class="card onboarding-card xo-placement" aria-live="polite">
    <span class="eyebrow">Test de placement</span>
    <h1>Où en es-tu en fon ?</h1>

    <p v-if="state === 'loading'">Chargement du test…</p>

    <template v-else-if="state === 'error'">
      <p class="status-error">{{ message }}</p>
      <div class="onboarding-actions">
        <button class="button" type="button" @click="emit('skip')">Choisir moi-même</button>
      </div>
    </template>

    <template v-else-if="state === 'step' && step">
      <div class="xo-progress" role="progressbar" aria-valuemin="0" aria-valuemax="100" :aria-valuenow="progress">
        <span :style="{ width: progress + '%' }"></span>
      </div>
      <p class="hint">Étape {{ index + 1 }} sur {{ steps.length }} · {{ step.label }}</p>
      <p class="story-copy">{{ step.instruction }}</p>

      <!-- Écoute : on écoute, on choisit la bonne traduction -->
      <template v-if="objective && step.id === 'ecoute'">
        <audio v-if="audioUrl" :src="audioUrl" controls preload="auto"></audio>
        <div class="xo-placement-choices">
          <button
            v-for="c in choices"
            :key="c"
            type="button"
            class="button button-secondary"
            :disabled="checked !== null"
            @click="checkChoice(c)"
          >
            {{ c }}
          </button>
        </div>
      </template>

      <!-- Écrit : dictée -->
      <template v-else-if="objective && step.id === 'ecrit'">
        <audio v-if="audioUrl" :src="audioUrl" controls preload="auto"></audio>
        <p v-else-if="prompt?.french_text" class="locked-text">« {{ prompt.french_text }} »</p>
        <textarea v-model="typed" class="xo-fon" lang="fon" rows="2" maxlength="200" inputmode="none" :disabled="checked !== null"></textarea>
        <FonKeyboard @key="onKey" />
        <button class="button" type="button" :disabled="!typed.trim() || checked !== null" @click="checkTyped">Vérifier</button>
      </template>

      <!-- Auto-évaluation -->
      <template v-else>
        <p class="hint">
          Étape en auto-évaluation : les phrases de test validées par un locuteur ne sont pas
          encore disponibles. Réponds honnêtement, tu pourras refaire le test plus tard.
        </p>
        <div class="onboarding-actions">
          <button class="button button-secondary" type="button" @click="answer(false)">Pas encore</button>
          <button class="button" type="button" @click="answer(true)">Oui, je peux</button>
        </div>
      </template>

      <template v-if="checked !== null">
        <p class="hint" role="status">{{ checked ? "Bonne réponse !" : "Pas tout à fait. Ce n'est pas grave." }}</p>
        <button class="button" type="button" @click="answer(checked)">Continuer</button>
      </template>

      <button class="button button-secondary" type="button" @click="emit('skip')">Passer le test</button>
    </template>

    <template v-else-if="state === 'result' && result">
      <p class="story-copy">
        <template v-if="result.recommended_mode === 'voix_ecrit'">
          Tu es à l'aise pour lire et écrire le fon : on te propose <strong>Voix + écrit</strong>.
        </template>
        <template v-else>
          On te propose <strong>Voix seule</strong> : tu parles, et l'écriture n'est jamais obligatoire.
          Tu pourras refaire le test dans quelques jours.
        </template>
      </p>
      <p v-if="message" class="hint">{{ message }}</p>
      <div class="onboarding-actions">
        <button
          class="button"
          type="button"
          @click="emit('done', result.recommended_mode === 'voix_ecrit' ? 'audio_text' : 'audio_only')"
        >
          Continuer
        </button>
        <button class="button button-secondary" type="button" @click="emit('skip')">Choisir moi-même</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.xo-placement-choices {
  display: grid;
  gap: 8px;
}
.xo-placement .onboarding-actions {
  display: grid;
  gap: 10px;
}
.xo-placement .button {
  width: 100%;
}
</style>
