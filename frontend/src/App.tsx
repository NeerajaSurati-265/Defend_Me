import { Route, Routes } from "react-router";
import { Shell } from "./components/Shell";
import { GrowthEntry, GrowthPage } from "./pages/Growth";
import { History } from "./pages/History";
import { Home } from "./pages/Home";
import { Interview } from "./pages/Interview";
import { NewProject } from "./pages/NewProject";
import { ProjectPage } from "./pages/ProjectPage";
import { ReportPage } from "./pages/ReportPage";

export function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Home />} />
        <Route path="new" element={<NewProject />} />
        <Route path="projects/:id" element={<ProjectPage />} />
        <Route path="interviews/:id" element={<Interview />} />
        <Route path="reports/:id" element={<ReportPage />} />
        <Route path="growth" element={<GrowthEntry />} />
        <Route path="projects/:id/growth" element={<GrowthPage />} />
        <Route path="history" element={<History />} />
        <Route
          path="*"
          element={
            <div className="stack">
              <h1>This page doesn't exist</h1>
              <p>
                <a href="/">Go to the home page</a>
              </p>
            </div>
          }
        />
      </Route>
    </Routes>
  );
}
