import React from "react";
import { Pressable, StyleSheet, Text } from "react-native";

type Props = {
  label: string;
  onPress: () => void;
  disabled?: boolean;
  tone?: "primary" | "secondary" | "danger";
};

export function PrimaryButton({ label, onPress, disabled = false, tone = "primary" }: Props) {
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled}
      onPress={onPress}
      style={({ pressed }) => [
        styles.button,
        styles[tone],
        disabled && styles.disabled,
        pressed && !disabled && styles.pressed
      ]}
    >
      <Text style={[styles.label, tone === "secondary" && styles.secondaryLabel]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  button: {
    alignItems: "center",
    borderRadius: 8,
    minHeight: 46,
    justifyContent: "center",
    paddingHorizontal: 14,
    paddingVertical: 10
  },
  primary: {
    backgroundColor: "#0b6bcb"
  },
  secondary: {
    backgroundColor: "#e6f6ff",
    borderColor: "#91d5ff",
    borderWidth: 1
  },
  danger: {
    backgroundColor: "#ba2525"
  },
  disabled: {
    opacity: 0.45
  },
  pressed: {
    transform: [{ scale: 0.99 }]
  },
  label: {
    color: "#ffffff",
    fontSize: 15,
    fontWeight: "800"
  },
  secondaryLabel: {
    color: "#075985"
  }
});

