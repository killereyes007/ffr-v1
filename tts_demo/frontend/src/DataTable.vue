<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import DataTables from "datatables.net-dt";
import "datatables.net-dt/css/dataTables.dataTables.min.css";

// Tableau DataTables (tri, recherche, pagination) alimenté par un tableau
// d'objets. Les colonnes décrivent le rendu ; les boutons d'action portent
// data-action / data-id et remontent par l'évènement « action ».
type Row = Record<string, unknown>;
const props = withDefaults(
  defineProps<{
    rows: Row[];
    columns: Record<string, unknown>[];
    order?: [number, "asc" | "desc"][];
    pageLength?: number;
    label?: string;
  }>(),
  { order: () => [], pageLength: 10, label: "Tableau de données" },
);
const emit = defineEmits<{ (e: "action", action: string, id: string): void }>();

const table = ref<HTMLTableElement | null>(null);
// eslint-disable-next-line @typescript-eslint/no-explicit-any
let instance: any = null;

const french = {
  search: "Rechercher :",
  searchPlaceholder: "Mot, domaine…",
  lengthMenu: "Afficher _MENU_ lignes",
  info: "_START_ à _END_ sur _TOTAL_",
  infoEmpty: "Aucune ligne",
  infoFiltered: "(filtré sur _MAX_)",
  zeroRecords: "Aucun résultat",
  emptyTable: "Aucune donnée à afficher",
  paginate: { first: "«", previous: "‹", next: "›", last: "»" },
};

function build() {
  if (!table.value) return;
  instance = new DataTables(table.value, {
    data: props.rows,
    columns: props.columns,
    order: props.order,
    pageLength: props.pageLength,
    lengthMenu: [10, 25, 50, 100],
    language: french,
    autoWidth: false,
    layout: {
      topStart: "pageLength",
      topEnd: "search",
      bottomStart: "info",
      bottomEnd: "paging",
    },
  });
}

function reload() {
  if (!instance) return;
  instance.clear();
  instance.rows.add(props.rows);
  instance.draw(false);
}

function onClick(event: MouseEvent) {
  const button = (event.target as HTMLElement).closest<HTMLElement>("[data-action]");
  if (button?.dataset.action && button.dataset.id) emit("action", button.dataset.action, button.dataset.id);
}

onMounted(build);
watch(() => props.rows, reload);
onBeforeUnmount(() => {
  instance?.destroy();
  instance = null;
});
</script>

<template>
  <div class="xd-datatable" @click="onClick">
    <table ref="table" class="display" style="width: 100%" :aria-label="label"></table>
  </div>
</template>
