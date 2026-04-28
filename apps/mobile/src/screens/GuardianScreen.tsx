import React, { useState } from "react";
import { ActivityIndicator, Platform, StyleSheet, Text, TextInput, View } from "react-native";
import { apiGet, apiPost } from "../api/client";
import { PrimaryButton } from "../components/PrimaryButton";

type Props = {
  apiBaseUrl: string;
};

type Challenge = {
  otp: string;
  magicLink: string;
  expiresAt: string;
};

export function GuardianScreen({ apiBaseUrl }: Props) {
  const [email, setEmail] = useState("guardian@example.com");
  const [otp, setOtp] = useState("");
  const [magicLinkToken, setMagicLinkToken] = useState("");
  const [token, setToken] = useState("");
  const [studentId, setStudentId] = useState("student_dev");
  const [studentName, setStudentName] = useState("New Student");
  const [gradeLevel, setGradeLevel] = useState("3");
  const [sessionId, setSessionId] = useState("");
  const [challenge, setChallenge] = useState<Challenge | null>(null);
  const [inviteCode, setInviteCode] = useState<string | null>(null);
  const [progress, setProgress] = useState<string | null>(null);
  const [transcript, setTranscript] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function requestLink() {
    await run(async () => {
      const nextChallenge = await apiPost<Challenge>(apiBaseUrl, "/v1/auth/request-link", {
        email
      });
      setChallenge(nextChallenge);
      setOtp(nextChallenge.otp);
      setMagicLinkToken(readMagicLinkToken(nextChallenge.magicLink));
    });
  }

  async function verifyOtp() {
    await run(async () => {
      const result = await apiPost<{ token: string }>(apiBaseUrl, "/v1/auth/verify-otp", {
        email,
        otp,
        magicLinkToken
      });
      setToken(result.token);
    });
  }

  async function createStudentInvite() {
    await run(async () => {
      const invite = await apiPost<{ code: string }>(
        apiBaseUrl,
        "/v1/invites/create",
        {
          role: "student",
          studentName,
          gradeLevel: Number(gradeLevel)
        },
        { token }
      );
      setInviteCode(invite.code);
    });
  }

  async function loadProgress() {
    await run(async () => {
      const result = await apiGet<unknown>(
        apiBaseUrl,
        `/v1/guardian/students/${studentId}/progress`,
        { token }
      );
      setProgress(JSON.stringify(result, null, 2));
    });
  }

  async function loadTranscript() {
    await run(async () => {
      const result = await apiGet<unknown>(
        apiBaseUrl,
        `/v1/guardian/sessions/${sessionId}/transcript`,
        { token }
      );
      setTranscript(JSON.stringify(result, null, 2));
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
        <Text style={styles.sectionTitle}>Guardian login</Text>
        <Text style={styles.label}>Email</Text>
        <TextInput
          value={email}
          onChangeText={setEmail}
          autoCapitalize="none"
          autoCorrect={false}
          style={styles.input}
        />
        <PrimaryButton label="Request Link" onPress={requestLink} disabled={loading} />

        {challenge ? (
          <View style={styles.notice}>
            <Text style={styles.noticeText}>Development OTP: {challenge.otp}</Text>
            <Text style={styles.noticeMeta}>Expires {challenge.expiresAt}</Text>
          </View>
        ) : null}

        <Text style={styles.label}>OTP</Text>
        <TextInput value={otp} onChangeText={setOtp} keyboardType="number-pad" style={styles.input} />
        <Text style={styles.label}>Magic link token</Text>
        <TextInput
          value={magicLinkToken}
          onChangeText={setMagicLinkToken}
          autoCapitalize="none"
          autoCorrect={false}
          style={styles.input}
        />
        <PrimaryButton label="Verify OTP" onPress={verifyOtp} disabled={loading} />
        {token ? <Text style={styles.success}>Signed in</Text> : null}
      </View>

      <View style={styles.panel}>
        <Text style={styles.sectionTitle}>Invite management</Text>
        <Text style={styles.label}>Student name</Text>
        <TextInput value={studentName} onChangeText={setStudentName} style={styles.input} />
        <Text style={styles.label}>Grade</Text>
        <TextInput value={gradeLevel} onChangeText={setGradeLevel} keyboardType="number-pad" style={styles.input} />
        <PrimaryButton
          label="Create Student Invite"
          onPress={createStudentInvite}
          disabled={loading || !token}
        />
        {inviteCode ? <Text style={styles.inviteCode}>Invite code: {inviteCode}</Text> : null}
      </View>

      <View style={styles.panel}>
        <Text style={styles.sectionTitle}>Progress and transcripts</Text>
        <Text style={styles.label}>Student ID</Text>
        <TextInput value={studentId} onChangeText={setStudentId} style={styles.input} />
        <PrimaryButton label="Load Progress" onPress={loadProgress} disabled={loading || !token} />
        {progress ? <Text style={styles.jsonBlock}>{progress}</Text> : null}

        <Text style={styles.label}>Session ID</Text>
        <TextInput value={sessionId} onChangeText={setSessionId} style={styles.input} />
        <PrimaryButton
          label="Load Transcript"
          onPress={loadTranscript}
          disabled={loading || !token || !sessionId}
        />
        {transcript ? <Text style={styles.jsonBlock}>{transcript}</Text> : null}
      </View>

      {loading ? <ActivityIndicator color="#0b6bcb" /> : null}
      {error ? <Text style={styles.error}>{error}</Text> : null}
    </View>
  );
}

function readMagicLinkToken(magicLink: string) {
  const marker = "token=";
  const index = magicLink.indexOf(marker);
  if (index === -1) {
    return "";
  }
  return decodeURIComponent(magicLink.slice(index + marker.length));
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
  notice: {
    backgroundColor: "#fffbea",
    borderColor: "#f7c948",
    borderRadius: 8,
    borderWidth: 1,
    gap: 3,
    padding: 10
  },
  noticeText: {
    color: "#8d2b0b",
    fontSize: 14,
    fontWeight: "800"
  },
  noticeMeta: {
    color: "#8d2b0b",
    fontSize: 12
  },
  success: {
    color: "#1b5e20",
    fontSize: 14,
    fontWeight: "800"
  },
  inviteCode: {
    backgroundColor: "#e3f9e5",
    borderColor: "#57ae5b",
    borderRadius: 8,
    borderWidth: 1,
    color: "#1b5e20",
    fontSize: 15,
    fontWeight: "800",
    padding: 10
  },
  jsonBlock: {
    backgroundColor: "#f0f4f8",
    borderRadius: 8,
    color: "#102a43",
    fontFamily: Platform.select({ ios: "Menlo", android: "monospace", default: "monospace" }),
    fontSize: 12,
    padding: 10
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
