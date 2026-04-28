import React, { useState } from "react";
import {
  KeyboardAvoidingView,
  Platform,
  SafeAreaView,
  ScrollView,
  StatusBar,
  StyleSheet,
  Text,
  TextInput,
  View
} from "react-native";
import { GuardianScreen } from "./src/screens/GuardianScreen";
import { StudentScreen } from "./src/screens/StudentScreen";
import { RoleTab } from "./src/components/RoleTab";

const DEFAULT_API_URL = "http://localhost:8787";

export default function App() {
  const [role, setRole] = useState<"student" | "guardian">("student");
  const [apiBaseUrl, setApiBaseUrl] = useState(DEFAULT_API_URL);

  return (
    <SafeAreaView style={styles.safeArea}>
      <StatusBar barStyle="dark-content" />
      <KeyboardAvoidingView
        behavior={Platform.OS === "ios" ? "padding" : undefined}
        style={styles.keyboardAvoidingView}
      >
        <ScrollView keyboardShouldPersistTaps="handled" contentContainerStyle={styles.content}>
          <View style={styles.header}>
            <View>
              <Text style={styles.title}>Uncle GPT</Text>
              <Text style={styles.subtitle}>K-6 math tutor</Text>
            </View>
            <View style={styles.roleTabs}>
              <RoleTab label="Student" active={role === "student"} onPress={() => setRole("student")} />
              <RoleTab
                label="Guardian"
                active={role === "guardian"}
                onPress={() => setRole("guardian")}
              />
            </View>
          </View>

          <View style={styles.apiPanel}>
            <Text style={styles.label}>API server</Text>
            <TextInput
              value={apiBaseUrl}
              onChangeText={setApiBaseUrl}
              autoCapitalize="none"
              autoCorrect={false}
              style={styles.input}
            />
          </View>

          {role === "student" ? (
            <StudentScreen apiBaseUrl={apiBaseUrl} />
          ) : (
            <GuardianScreen apiBaseUrl={apiBaseUrl} />
          )}
        </ScrollView>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: "#f7f7f3"
  },
  keyboardAvoidingView: {
    flex: 1
  },
  content: {
    padding: 16,
    gap: 16
  },
  header: {
    gap: 12
  },
  title: {
    color: "#1f2933",
    fontSize: 30,
    fontWeight: "800"
  },
  subtitle: {
    color: "#52606d",
    fontSize: 15,
    marginTop: 2
  },
  roleTabs: {
    flexDirection: "row",
    gap: 8
  },
  apiPanel: {
    backgroundColor: "#ffffff",
    borderColor: "#d9e2ec",
    borderRadius: 8,
    borderWidth: 1,
    padding: 12,
    gap: 8
  },
  label: {
    color: "#334e68",
    fontSize: 13,
    fontWeight: "700"
  },
  input: {
    minHeight: 44,
    borderColor: "#bcccdc",
    borderRadius: 6,
    borderWidth: 1,
    color: "#102a43",
    fontSize: 15,
    paddingHorizontal: 10,
    paddingVertical: 8
  }
});

