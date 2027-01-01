import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "@/app/App";
import { resetListFiltersOnReload } from "@/shared/lib/listReset";

import "@/shared/styles/global.css";

resetListFiltersOnReload();

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
