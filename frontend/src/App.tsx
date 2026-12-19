import { Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Queue from "./pages/Queue";
import Score from "./pages/Score";
import ThresholdLab from "./pages/ThresholdLab";
import Report from "./pages/Report";
import { Card, Empty } from "./components/ui";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Queue />} />
        <Route path="score" element={<Score />} />
        <Route path="threshold" element={<ThresholdLab />} />
        <Route path="report" element={<Report />} />
        <Route path="*" element={<Card><Empty message="This page does not exist." /></Card>} />
      </Route>
    </Routes>
  );
}
