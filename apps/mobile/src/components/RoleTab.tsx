import React from "react";
import { Pressable, StyleSheet, Text } from "react-native";

type Props = {
  label: string;
  active: boolean;
  onPress: () => void;
};

export function RoleTab({ label, active, onPress }: Props) {
  return (
    <Pressable
      accessibilityRole="tab"
      accessibilityState={{ selected: active }}
      onPress={onPress}
      style={[styles.tab, active && styles.activeTab]}
    >
      <Text style={[styles.label, active && styles.activeLabel]}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  tab: {
    alignItems: "center",
    backgroundColor: "#ffffff",
    borderColor: "#cbd2d9",
    borderRadius: 8,
    borderWidth: 1,
    flex: 1,
    minHeight: 44,
    justifyContent: "center",
    paddingHorizontal: 12
  },
  activeTab: {
    backgroundColor: "#103b5f",
    borderColor: "#103b5f"
  },
  label: {
    color: "#334e68",
    fontSize: 14,
    fontWeight: "800"
  },
  activeLabel: {
    color: "#ffffff"
  }
});

