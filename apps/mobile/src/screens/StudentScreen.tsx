import React, { useState } from "react";
import { ActivityIndicator, StyleSheet, Text, TextInput, View } from "react-native";
import { apiGet, apiPost, idempotencyKey, SessionState } from "../api/client";
import { PrimaryButton } from "../components/PrimaryButton";
import { RoleTab } from "../components/RoleTab";

type Props = {
  apiBaseUrl: string;
};

export function StudentScreen({ apiBaseUrl }: Props) {
  const [studentId, setStudentId] = useState("student_dev");
  const [gradeLevel, setGradeLevel] = useState(3);
  const [prompt, setPrompt] = useState("What is 6 + 7?");
  const [session, setSession] = useState<SessionState | null>(null);
  const [answer, setAnswer] = useState("");
  const [feedback, setFeedback] = useState<string | null>(null);
  const [hint, setHint] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function startSession() {
    await run(async () => {
      const nextSession = await apiPost<SessionState>(
        apiBaseUrl,
        "/v1/sessions/start",
        { studentId, gradeLevel, prompt },
        { idempotencyKey: idempotencyKey("start-session") }
      );
      setSession(nextSession);
      setAnswer("");
      setFeedback(null);
      setHint(null);
    });
  }

  async function submitCurrentStep() {
    if (!session?.currentStep) {
      return;
    }

    await run(async () => {
      const result = await apiPost<{
        attempt: { correct: boolean; feedback: string };
        session: SessionState;
      }>(
        apiBaseUrl,
        `/v1/sessions/${session.id}/submit-step`,
        { answer },
        { idempotencyKey: idempotencyKey("submit-step") }
      );
      setSession(result.session);
      setFeedback(result.attempt.feedback);
      setHint(null);
      if (result.attempt.correct) {
        setAnswer("");
      }
    });
  }

  async function requestCurrentHint() {
    if (!session) {
      return;
    }

    await run(async () => {
      const result = await apiPost<{
        locked: boolean;
        message?: string;
        hint?: { text: string };
        session: SessionState;
      }>(apiBaseUrl, `/v1/sessions/${session.id}/request-hint`, {});
      setSession(result.session);
      setHint(result.locked ? result.message || null : result.hint?.text || null);
    });
  }

  async function refreshState() {
    if (!session) {
      return;
    }

    await run(async () => {
      setSession(await apiGet<SessionState>(apiBaseUrl, `/v1/sessions/${session.id}/state`));
    });
  }

  async function run(action: () => Promise<void>) {
    setLoading(true);
    setError(null);
    try {
      await action();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <View style={styles.stack}>
      <View style={styles.panel}>
        <Text style={styles.sectionTitle}>Student session</Text>
        <Text style={styles.label}>Student ID</Text>
        <TextInput value={studentId} onChangeText={setStudentId} style={styles.input} />

        <Text style={styles.label}>Grade</Text>
        <View style={styles.gradeTabs}>
          {[0, 1, 2, 3, 4, 5, 6].map((grade) => (
            <RoleTab
              key={grade}
              label={grade === 0 ? "K" : String(grade)}
              active={gradeLevel === grade}
              onPress={() => setGradeLevel(grade)}
            />
          ))}
        </View>

        <Text style={styles.label}>Math prompt</Text>
        <TextInput
          value={prompt}
          onChangeText={setPrompt}
          multiline
          style={[styles.input, styles.promptInput]}
        />
        <PrimaryButton label="Start" onPress={startSession} disabled={loading} />
      </View>

      {session ? (
        <View style={styles.panel}>
          <View style={styles.rowBetween}>
            <Text style={styles.sectionTitle}>Step {session.currentStep ? session.currentStep.index + 1 : session.stepCount} of {session.stepCount}</Text>
            <Text style={[styles.badge, session.status === "complete" && styles.completeBadge]}>
              {session.status}
            </Text>
          </View>
          <Text style={styles.meta}>{session.pathway.topic} · {session.pathway.source}</Text>

          {session.currentStep ? (
            <>
              <Text style={styles.question}>{session.currentStep.question}</Text>
              <TextInput
                value={answer}
                onChangeText={setAnswer}
                placeholder="Type your step answer"
                style={styles.input}
              />
              <View style={styles.actions}>
                <PrimaryButton label="Submit Step" onPress={submitCurrentStep} disabled={loading} />
                <PrimaryButton
                  label="Hint"
                  tone="secondary"
                  onPress={requestCurrentHint}
                  disabled={loading}
                />
              </View>
            </>
          ) : (
            <View style={styles.finalPanel}>
              <Text style={styles.finalLabel}>Final answer</Text>
              <Text style={styles.finalAnswer}>{session.finalAnswer}</Text>
            </View>
          )}

          {feedback ? <Text style={styles.feedback}>{feedback}</Text> : null}
          {hint ? <Text style={styles.hint}>{hint}</Text> : null}
          <PrimaryButton label="Refresh" tone="secondary" onPress={refreshState} disabled={loading} />
        </View>
      ) : null}

      {loading ? <ActivityIndicator color="#0b6bcb" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  stack: {
    gap: 14
  },
  panel: {
    backgroundColor: "#ffffff",
    borderColor: "#d9e2ec",
    borderRadius: 8,
    borderWidth: 1,
    gap: 10,
    padding: 14
  },
  sectionTitle: {
    color: "#102a43",
    fontSize: 18,
    fontWeight: "800"
  },
  label: {
    color: "#334e68",
    fontSize: 13,
    fontWeight: "700"
  },
  input: {
    borderColor: "#bcccdc",
    borderRadius: 6,
    borderWidth: 1,
    color: "#102a43",
    fontSize: 15,
    minHeight: 44,
    paddingHorizontal: 10,
    paddingVertical: 8
  },
  promptInput: {
    minHeight: 92,
    textAlignVertical: "top"
  },
  gradeTabs: {
    flexDirection: "row",
    gap: 6
  },
  rowBetween: {
    alignItems: "center",
    flexDirection: "row",
    gap: 8,
    justifyContent: "space-between"
  },
  badge: {
    backgroundColor: "#fffbea",
    borderColor: "#f7c948",
    borderRadius: 999,
    borderWidth: 1,
    color: "#8d2b0b",
    fontSize: 12,
    fontWeight: "800",
    overflow: "hidden",
    paddingHorizontal: 10,
    paddingVertical: 4
  },
  completeBadge: {
    backgroundColor: "#e3f9e5",
    borderColor: "#57ae5b",
    color: "#1b5e20"
  },
  meta: {
    color: "#627d98",
    fontSize: 13
  },
  question: {
    color: "#102a43",
    fontSize: 20,
    fontWeight: "700",
    lineHeight: 27
  },
  actions: {
    gap: 8
  },
  feedback: {
    color: "#1f2933",
    fontSize: 14,
    fontWeight: "700"
  },
  hint: {
    backgroundColor: "#e3f8ff",
    borderColor: "#7cc4fa",
    borderRadius: 8,
    borderWidth: 1,
    color: "#035388",
    fontSize: 14,
    padding: 10
  },
  finalPanel: {
    backgroundColor: "#e3f9e5",
    borderColor: "#57ae5b",
    borderRadius: 8,
    borderWidth: 1,
    gap: 4,
    padding: 12
  },
  finalLabel: {
    color: "#1b5e20",
    fontSize: 13,
    fontWeight: "800"
  },
  finalAnswer: {
    color: "#102a43",
    fontSize: 26,
    fontWeight: "900"
  },
  error: {
    backgroundColor: "#ffebe6",
    borderColor: "#ff8f73",
    borderRadius: 8,
    borderWidth: 1,
    color: "#a61b1b",
    fontSize: 14,
    padding: 10
  }
});

