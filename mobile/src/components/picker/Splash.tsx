import { useEffect, useState } from "react";
import { Animated, StyleSheet, Text, View } from "react-native";

// Survives navigation, so the splash plays once per app start (not on every "Switch").
let played = false;

const MIN_MS = 1400;

interface Props {
  /** Keep the splash up while the stored customer is being resumed. */
  hold: boolean;
}

/** Launch splash (design 01 / web Splash.tsx): big logo, "MFS Next", "Next-Generation MFS", then fades out. */
export function Splash({ hold }: Props) {
  const [show, setShow] = useState(() => !played);
  const [minDone, setMinDone] = useState(false);
  const [opacity] = useState(() => new Animated.Value(1));
  const [rise] = useState(() => new Animated.Value(0));

  useEffect(() => {
    played = true;
    Animated.timing(rise, { toValue: 1, duration: 700, useNativeDriver: true }).start();
    const t = setTimeout(() => setMinDone(true), MIN_MS);
    return () => clearTimeout(t);
  }, [rise]);

  useEffect(() => {
    if (!show || hold || !minDone) return;
    Animated.timing(opacity, { toValue: 0, duration: 350, useNativeDriver: true }).start(() => setShow(false));
  }, [show, hold, minDone, opacity]);

  if (!show) return null;

  return (
    <Animated.View style={[StyleSheet.absoluteFill, { opacity, zIndex: 50 }]} accessibilityElementsHidden importantForAccessibility="no-hide-descendants">
      <View className="flex-1 items-center justify-center overflow-hidden bg-bk-600">
        <View pointerEvents="none" className="absolute -left-20 -top-20 h-72 w-72 rounded-full bg-fuchsia-400/30" />
        <View pointerEvents="none" className="absolute -bottom-24 -right-16 h-72 w-72 rounded-full bg-violet-500/30" />
        <Animated.View
          style={{
            opacity: rise,
            transform: [{ scale: rise.interpolate({ inputRange: [0, 1], outputRange: [0.8, 1] }) }],
          }}
        >
          <View className="h-24 w-24 flex-row items-center justify-center rounded-[28px] bg-white shadow-2xl">
            <Text className="text-[60px] font-black leading-none text-bk-500">N</Text>
            <Text className="-ml-0.5 text-[52px] font-black leading-none text-accent">›</Text>
          </View>
        </Animated.View>
        <Animated.View style={{ opacity: rise, transform: [{ translateY: rise.interpolate({ inputRange: [0, 1], outputRange: [12, 0] }) }] }}>
          <Text className="mt-7 text-center text-4xl font-extrabold tracking-tight text-white">MFS Next</Text>
          <Text className="mt-2 text-center text-sm font-medium uppercase tracking-[3px] text-white/80">Next-Generation MFS</Text>
        </Animated.View>
      </View>
    </Animated.View>
  );
}
