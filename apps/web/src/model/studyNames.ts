const STUDY_NAMES: Record<string, string> = { load_flow: "Load flow", short_circuit: "Short circuit", motor_starting: "Motor starting" };
/** Reader-facing name of a stored study type. */
export const studyName = (id: string | null | undefined) => STUDY_NAMES[id ?? ""] ?? (id ?? "").replace(/_/g, " ");
