// jQuery exposé en global : Select2 s'y accroche à son chargement.
// Select2 est branché ici, une seule fois.
import $ from "jquery";
import select2 from "select2";

const w = window as unknown as { $?: typeof $; jQuery?: typeof $ };
w.$ = $;
w.jQuery = $;
// Le module select2 est une fabrique : on lui donne explicitement notre jQuery.
(select2 as unknown as (root: Window, jq: typeof $) => void)(window, $);

export default $;
