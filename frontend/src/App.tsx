import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { WorkspacePage } from "./pages/WorkspacePage";

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<WorkspacePage />} />
        <Route path="/app/*" element={<WorkspacePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
};

export default App;
