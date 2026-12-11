import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import "./index.css";
import Layout from "./components/Layout";
import Home from "./pages/Home";
import Leaderboard from "./pages/Leaderboard";
import Challenges from "./pages/Challenges";
import ChallengeDetail from "./pages/ChallengeDetail";
import Arena from "./pages/Arena";
import Runner from "./pages/Runner";
import RunDetail from "./pages/RunDetail";
import ModelProfile from "./pages/ModelProfile";
import Methodology from "./pages/Methodology";
import SettingsPage from "./pages/Settings";
import { Empty, LinkButton } from "./components/ui";
import StaticNotice from "./pages/StaticNotice";
import StaticSettings from "./pages/StaticSettings";
import { STATIC } from "./lib/api";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Home />} />
          <Route path="leaderboard" element={<Leaderboard />} />
          <Route path="challenges" element={<Challenges />} />
          <Route path="challenges/:id" element={<ChallengeDetail />} />
          <Route path="arena" element={<Arena />} />
          <Route path="run" element={STATIC ? <StaticNotice /> : <Runner />} />
          <Route path="runs/:id" element={<RunDetail />} />
          <Route path="model" element={<ModelProfile />} />
          <Route path="methodology" element={<Methodology />} />
          <Route path="settings" element={STATIC ? <StaticSettings /> : <SettingsPage />} />
          <Route path="*" element={<Empty title="Page not found"><LinkButton to="/">Back home</LinkButton></Empty>} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
