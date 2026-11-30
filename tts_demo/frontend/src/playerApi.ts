// Appels serveur du joueur : consentement versionné, profil, statuts, retrait
// et effacement. La clé secrète remise au premier consentement reste sur
// l'appareil ; sans elle, personne ne peut agir sur les données du joueur.

import { CONSENT_VERSION, CONSENT_VERSION_KEY } from "./consent";
import { getSpeakerIdentity, peekSpeakerId, resetSpeakerId } from "./identity";

const SPEAKER_KEY = "fonSpeakerKey";

export interface ConsentChoices {
  ageConfirmed: boolean;
  voiceAndText: boolean;
  profile: boolean;
  publication: boolean;
}

export type ServerStatus = "recu" | "relecture" | "expert" | "valide" | "rejete";

export interface ServerContribution {
  id: string;
  text: string;
  domain_id: string | null;
  status: ServerStatus;
  created_at: string | null;
}

export class PlayerApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

function read(key: string): string | null {
  try {
    return localStorage.getItem(key);
  } catch {
    return null;
  }
}

function write(key: string, value: string | null): void {
  try {
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // stockage indisponible : l'information reste en mémoire pour cette page
  }
}

/** Oublie l'accord local (le serveur l'a refusé ou le texte a changé). */
export function forgetLocalConsent(): void {
  write(CONSENT_VERSION_KEY, null);
}

function playerHeaders(): Record<string, string> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const speakerId = peekSpeakerId();
  const key = read(SPEAKER_KEY);
  if (speakerId) headers["X-Speaker-Id"] = speakerId;
  if (key) headers["X-Speaker-Key"] = key;
  return headers;
}

async function call<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new PlayerApiError("Pas de connexion au serveur. Vérifie ton réseau et réessaie.", 0);
  }
  let data: unknown = null;
  try {
    data = await response.json();
  } catch {
    // réponse vide ou non JSON
  }
  if (!response.ok) {
    const detail =
      typeof data === "object" && data !== null && "detail" in data
        ? String((data as { detail: unknown }).detail)
        : "Le serveur n'a pas pu traiter la demande.";
    throw new PlayerApiError(detail, response.status);
  }
  return data as T;
}

/**
 * Enregistre l'accord sur le serveur. Au premier accord, le serveur remet une
 * clé secrète, gardée sur l'appareil. Si l'identifiant local est inconnu du
 * serveur avec cette clé (clé perdue), on repart d'un nouvel identifiant.
 */
export async function registerConsent(choices: ConsentChoices, speakerLabel: string): Promise<void> {
  getSpeakerIdentity(); // garantit un identifiant
  const body = JSON.stringify({
    version: CONSENT_VERSION,
    speaker_label: speakerLabel,
    age_confirmed: choices.ageConfirmed,
    voice_and_text: choices.voiceAndText,
    profile: choices.profile,
    publication: choices.publication,
  });
  type Result = { speaker_key: string | null };
  let result: Result;
  try {
    result = await call<Result>("/player/consent", { method: "POST", headers: playerHeaders(), body });
  } catch (error) {
    if (!(error instanceof PlayerApiError) || error.status !== 403) throw error;
    // Identifiant connu du serveur mais clé absente ou perdue sur cet appareil.
    resetSpeakerId();
    write(SPEAKER_KEY, null);
    result = await call<Result>("/player/consent", { method: "POST", headers: playerHeaders(), body });
  }
  if (result.speaker_key) write(SPEAKER_KEY, result.speaker_key);
  write(CONSENT_VERSION_KEY, CONSENT_VERSION);
}

export async function saveServerProfile(profile: { ageRange: string; region: string; variant: string }): Promise<void> {
  await call("/player/profile", {
    method: "POST",
    headers: playerHeaders(),
    body: JSON.stringify({ age_range: profile.ageRange, region: profile.region, variant: profile.variant }),
  });
}

export async function fetchMyContributions(): Promise<ServerContribution[]> {
  const data = await call<{ contributions: ServerContribution[] }>("/player/contributions", {
    method: "GET",
    headers: playerHeaders(),
  });
  return data.contributions;
}

/** Retire l'accord : les contributions sortent du corpus, même validées. */
export async function withdrawOnServer(): Promise<number> {
  const data = await call<{ contributions_withdrawn: number }>("/player/withdraw", {
    method: "POST",
    headers: playerHeaders(),
  });
  return data.contributions_withdrawn;
}

/** Efface les enregistrements et les données du joueur sur le serveur. */
export async function deleteOnServer(): Promise<number> {
  const data = await call<{ contributions_deleted: number }>("/player/delete", {
    method: "POST",
    headers: playerHeaders(),
  });
  return data.contributions_deleted;
}

/** Le joueur a-t-il une clé (donc un compte côté serveur) sur cet appareil ? */
export function hasServerAccount(): boolean {
  return Boolean(read(SPEAKER_KEY) && peekSpeakerId());
}

// ------------------------------------------- Écris ce que tu entends (B) ---

export interface TranscribeItem {
  id: string;
  domain_id: string | null;
  audio_seconds: number | null;
  french_text: string | null;
}

/** Un enregistrement d'un autre joueur, sans texte, à écrire. null : plus rien à transcrire. */
export async function fetchTranscribeItem(exclude: string[]): Promise<TranscribeItem | null> {
  const query = exclude.length ? `?exclude=${encodeURIComponent(exclude.join(","))}` : "";
  const data = await call<{ item: TranscribeItem | null }>(`/game/transcribe/next${query}`, {
    method: "GET",
    headers: playerHeaders(),
  });
  return data.item;
}

/** L'audio demande les en-têtes du joueur : on le récupère en blob. */
export async function fetchTranscribeAudio(id: string): Promise<string> {
  const response = await fetch(`/game/transcribe/audio/${encodeURIComponent(id)}`, { headers: playerHeaders() });
  if (!response.ok) throw new PlayerApiError("Enregistrement indisponible.", response.status);
  return URL.createObjectURL(await response.blob());
}

export async function submitTranscription(id: string, fonText: string): Promise<void> {
  await call("/game/transcribe", {
    method: "POST",
    headers: playerHeaders(),
    body: JSON.stringify({ contribution_id: id, fon_text: fonText }),
  });
}

// --------------------------------------------- Proposer un mot ou une expression ---

export interface MySuggestion {
  id: string;
  domain_id: string;
  kind: "mot" | "phrase";
  french_text: string;
  status: "a_valider" | "accepte" | "refuse";
  reason: string | null;
}

export async function suggestWord(domainId: string, kind: "mot" | "phrase", frenchText: string): Promise<void> {
  await call("/game/suggestions", {
    method: "POST",
    headers: playerHeaders(),
    body: JSON.stringify({ domain_id: domainId, kind, french_text: frenchText }),
  });
}

export async function fetchMySuggestions(): Promise<MySuggestion[]> {
  const data = await call<{ suggestions: MySuggestion[] }>("/game/suggestions/mine", {
    method: "GET",
    headers: playerHeaders(),
  });
  return data.suggestions;
}

// ------------------------------------------------ Niveau et points (serveur) ---

export interface PlayerProgress {
  level: { n: number; name: string };
  sent: number;
  validated: number;
  rejected: number;
  validation_rate: number | null;
  effort_points: number;
  validated_points: number;
  points: number;
  percent: number;
  next: { n: number; name: string; sent_needed: number; min_ratio: number; ratio_ok: boolean; nomination: boolean } | null;
}

/** Niveau calculé par le serveur d'après les validations des experts. */
export async function fetchProgress(): Promise<PlayerProgress> {
  return call<PlayerProgress>("/player/progress", { method: "GET", headers: playerHeaders() });
}

// --------------------------------------------------------- Test de placement ---

export interface PlacementPrompt {
  id: string;
  french_text: string | null;
  expected_fon: string | null;
  audio_file: string | null;
}

export interface PlacementStep {
  id: "ecoute" | "voix" | "lecture" | "ecrit" | "tons";
  label: string;
  instruction: string;
  needs_writing: boolean;
  prompts: PlacementPrompt[];
}

export interface PlacementResult {
  recommended_mode: "voix_ecrit" | "voix_seule";
  passed_steps: number;
  can_retake?: boolean;
  retake_after?: string;
}

export async function fetchPlacementSteps(): Promise<PlacementStep[]> {
  const data = await call<{ steps: PlacementStep[] }>("/game/placement/steps", { method: "GET" });
  return data.steps;
}

export async function fetchPlacementResult(): Promise<PlacementResult | null> {
  const data = await call<{ result: PlacementResult | null }>("/game/placement/result", {
    method: "GET",
    headers: playerHeaders(),
  });
  return data.result;
}

export async function submitPlacement(steps: Record<string, boolean>): Promise<PlacementResult> {
  return call<PlacementResult>("/game/placement/result", {
    method: "POST",
    headers: playerHeaders(),
    body: JSON.stringify({ steps }),
  });
}
