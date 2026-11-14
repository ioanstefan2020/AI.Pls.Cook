import React from "react";
import ReactDOM from "react-dom/client";
import "./app/index.css";
import { App } from "./app/App";
import { FieldApp } from "./field/FieldApp";

// FieldApp is routed inside <App /> for both direct "/field" URL and header navigation
export { FieldApp };

const rootElement = document.getElementById("root");
if (rootElement) {
  ReactDOM.createRoot(rootElement).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
}
