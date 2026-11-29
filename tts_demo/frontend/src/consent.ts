/**
 * Version du texte de consentement affiché à l'écran « identify » d'App.vue.
 * À changer ici ET dans tts_demo/player_db.py (CONSENT_VERSION) dès que le
 * texte change : chaque joueur redonnera alors son accord une seule fois.
 */
export const CONSENT_VERSION = "2026-11-29";

/** Clé locale où l'on garde la version acceptée sur cet appareil. */
export const CONSENT_VERSION_KEY = "fonConsentVersion";
