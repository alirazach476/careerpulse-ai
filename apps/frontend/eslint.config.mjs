import next from "eslint-config-next";
import coreWebVitals from "eslint-config-next/core-web-vitals";
import typescript from "eslint-config-next/typescript";

const config = [
  ...(Array.isArray(next) ? next : [next]), ...coreWebVitals, ...typescript,
  { ignores: [".next/**", "node_modules/**", "next-env.d.ts"] },
  // reading the address bar, localStorage or the theme once on mount is a normal use of an effect here
  { rules: { "react-hooks/set-state-in-effect": "off" } },
];
export default config;
