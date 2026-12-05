import { type ReactNode, useEffect, useState } from "react";
import { Animated, type StyleProp, type ViewStyle } from "react-native";

interface Props {
  children: ReactNode;
  /** Slide in from this side ("up" rises from below). */
  from: "left" | "right" | "up";
  /** Seconds to wait before it shows, to stagger a reply. */
  delay?: number;
  style?: StyleProp<ViewStyle>;
}

/** Fades and slides its children in once, on mount (the web `in-l`, `in-r` and `rise` animations). */
export function Appear({ children, from, delay = 0, style }: Props) {
  const [v] = useState(() => new Animated.Value(0));
  useEffect(() => {
    const a = Animated.timing(v, { toValue: 1, duration: 320, delay: delay * 1000, useNativeDriver: true });
    a.start();
    return () => a.stop();
  }, [v, delay]);
  const offset = v.interpolate({ inputRange: [0, 1], outputRange: [from === "left" ? -12 : from === "right" ? 12 : 10, 0] });
  const transform = from === "up" ? [{ translateY: offset }] : [{ translateX: offset }];
  return <Animated.View style={[style, { opacity: v, transform }]}>{children}</Animated.View>;
}
