import { Route, Routes } from "react-router";
import { Shell } from "./components/Shell";
import { Home } from "./pages/Home";

export function App() {
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Home />} />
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
