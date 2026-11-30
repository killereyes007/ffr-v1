<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import $ from "./jq";
import "select2/dist/css/select2.min.css";

// Liste déroulante Select2 (recherche intégrée) liée à v-model.
// Le menu s'ouvre dans le conteneur de l'application pour hériter du thème.
interface Option {
  id: string;
  label: string;
}
const props = withDefaults(
  defineProps<{
    modelValue: string;
    options: Option[];
    placeholder?: string;
    label: string;
    allowClear?: boolean;
  }>(),
  { placeholder: "Choisir…", allowClear: false },
);
const emit = defineEmits<{ (e: "update:modelValue", value: string): void }>();

const select = ref<HTMLSelectElement | null>(null);
let ready = false;

function sync() {
  if (!select.value) return;
  $(select.value).val(props.modelValue).trigger("change.select2");
}

function mount() {
  if (!select.value) return;
  const el = $(select.value);
  el.select2({
    width: "100%",
    placeholder: props.placeholder,
    allowClear: props.allowClear,
    minimumResultsForSearch: 8,
    dropdownParent: $(select.value).closest(".xo-dash"),
    language: {
      noResults: () => "Aucun résultat",
      searching: () => "Recherche…",
    },
  });
  el.on("change", () => emit("update:modelValue", String(el.val() ?? "")));
  sync();
  ready = true;
}

onMounted(() => void nextTick(mount));
watch(() => props.modelValue, sync);
watch(
  () => props.options,
  () => void nextTick(sync),
  { deep: true },
);
onBeforeUnmount(() => {
  if (ready && select.value) $(select.value).off("change").select2("destroy");
});
</script>

<template>
  <select ref="select" :aria-label="label" class="xd-select2">
    <option v-if="allowClear" value=""></option>
    <option v-for="o in options" :key="o.id" :value="o.id">{{ o.label }}</option>
  </select>
</template>
