import type { CSSProperties, HTMLAttributes } from "react";

export interface PrismProps extends Omit<HTMLAttributes<HTMLDivElement>, "children"> {
  height?: number;
  baseWidth?: number;
  animationType?: "rotate" | "3drotate" | "rotate3d" | "hover" | "static";
  glow?: number;
  offset?: { x?: number; y?: number };
  noise?: number;
  scale?: number;
  hueShift?: number;
  colorFrequency?: number;
  colors?: string[];
  saturation?: number;
  timeScale?: number;
  interactive?: boolean;
  hoverStrength?: number;
  inertia?: number;
  intro?: boolean;
  resolution?: number;
  lightMode?: boolean;
  dpr?: number;
  className?: string;
  style?: CSSProperties;
}

declare function Prism(props: PrismProps): React.ReactElement;
export default Prism;
