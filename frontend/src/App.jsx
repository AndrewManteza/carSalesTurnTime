import { useEffect, useState } from 'react';
import { Routes, Route } from 'react-router-dom';
import Navbar from './components/navbar.jsx';
import Landing from './pages/landing.jsx';
import VehicleForm from './pages/VehicleForm.jsx';
import Results from './pages/results.jsx';
import About from './pages/about.jsx';
import Contact from './pages/contact.jsx';

const STORAGE_KEY = 'turnaround_session_predictions_v2';

export default function App() {
  const [sessionPredictions, setSessionPredictions] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      const parsed = saved ? JSON.parse(saved) : [];
      return Array.isArray(parsed)
        ? parsed.filter((p) => p && p.prediction_id != null)
        : [];
    } catch {
      return [];
    }
  });

  const [currentPrediction, setCurrentPrediction] = useState(
    () => sessionPredictions[0] || null
  );

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sessionPredictions));
    } catch {
      // Ignore storage quota errors
    }
  }, [sessionPredictions]);

  function handlePredictionCreated(newPrediction) {
    setSessionPredictions((prev) => [newPrediction, ...prev]);
    setCurrentPrediction(newPrediction);
  }

  return (
    <div className="min-h-screen bg-[#f2e8da] text-[#3b2418]">
      <Navbar />
      <main>
        <Routes>
          <Route path="/" element={<Landing />} />
          <Route
            path="/predict"
            element={<VehicleForm onPredictionCreated={handlePredictionCreated} />}
          />
          <Route
            path="/results"
            element={
              <Results
                currentPrediction={currentPrediction}
                sessionPredictions={sessionPredictions}
                onSelectPrediction={setCurrentPrediction}
              />
            }
          />
          <Route path="/about" element={<About />} />
          <Route path="/contact" element={<Contact />} />
          <Route path="*" element={<Landing />} />
        </Routes>
      </main>
    </div>
  );
}