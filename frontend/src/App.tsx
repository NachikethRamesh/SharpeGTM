import { Routes, Route } from "react-router-dom";
import { PipelineProvider } from "./hooks/usePipelineContext";
import { Layout } from "./components/Layout";
import { Dashboard } from "./pages/Dashboard";
import { IdentityResolution } from "./pages/IdentityResolution";
import { IntentScoring } from "./pages/IntentScoring";
import { OpportunityAttribution } from "./pages/OpportunityAttribution";
import { Ingestion } from "./pages/Ingestion";
import { ExaResearch } from "./pages/ExaResearch";
import { Settings } from "./pages/Settings";
import { AttributionRecords } from "./pages/AttributionRecords";
import { Faq } from "./pages/Faq";

export default function App() {
  return (
    <PipelineProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/ingestion" element={<Ingestion />} />
          <Route path="/identity-resolution" element={<IdentityResolution />} />
          <Route path="/account-enrichment" element={<ExaResearch />} />
          <Route path="/intent-scoring" element={<IntentScoring />} />
          <Route path="/opportunity-attribution" element={<OpportunityAttribution />} />
          <Route path="/attribution-records" element={<AttributionRecords />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/faq" element={<Faq />} />
        </Route>
      </Routes>
    </PipelineProvider>
  );
}
