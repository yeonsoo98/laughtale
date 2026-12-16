import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css";
import "./styles.css";
import "./analysis.css";
import "./saving.css";
import "./standards.css";
import "./landing.css";

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
