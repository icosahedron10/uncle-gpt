export type SessionState = {
  id: string;
  studentId: string;
  prompt: string;
  gradeLevel: number;
  status: "active" | "complete";
  pathway: {
    matched: boolean;
    source: string;
    pathwayId: string;
    topic: string;
    confidence: number;
  };
  masteryState: {
    unlockedStepIds: string[];
    completedStepIds: string[];
    finalAnswerUnlocked: boolean;
  };
  currentStep: null | {
    id: string;
    index: number;
    skill: string;
    question: string;
    hintAvailableAfterAttempts: number;
  };
  stepCount: number;
  attemptsForCurrentStep: number;
  finalAnswer: string | null;
};

type ApiOptions = {
  token?: string | null;
  idempotencyKey?: string;
};

export async function apiGet<T>(baseUrl: string, path: string, options: ApiOptions = {}) {
  return apiFetch<T>(baseUrl, path, {
    method: "GET",
    token: options.token
  });
}

export async function apiPost<T>(
  baseUrl: string,
  path: string,
  body: unknown,
  options: ApiOptions = {}
) {
  return apiFetch<T>(baseUrl, path, {
    method: "POST",
    body,
    token: options.token,
    idempotencyKey: options.idempotencyKey
  });
}

export function idempotencyKey(prefix: string) {
  return `${prefix}-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

async function apiFetch<T>(
  baseUrl: string,
  path: string,
  options: {
    method: "GET" | "POST";
    body?: unknown;
    token?: string | null;
    idempotencyKey?: string;
  }
) {
  const headers: Record<string, string> = {
    Accept: "application/json"
  };

  if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
  }

  if (options.token) {
    headers.Authorization = `Bearer ${options.token}`;
  }

  if (options.idempotencyKey) {
    headers["Idempotency-Key"] = options.idempotencyKey;
  }

  const response = await fetch(`${baseUrl.replace(/\/$/, "")}${path}`, {
    method: options.method,
    headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body)
  });

  const json = await response.json();
  if (!response.ok) {
    const message = json?.error?.message || `Request failed with status ${response.status}`;
    throw new Error(message);
  }

  return json as T;
}

