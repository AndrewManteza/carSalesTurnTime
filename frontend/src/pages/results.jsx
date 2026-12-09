import { useEffect, useState, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { getSimilar, explain, compare } from '../api.js';

export default function Results({
  currentPrediction,
  sessionPredictions = [],
  onSelectPrediction,
}) {
  // IDs of other session predictions selected for comparison
  const [compareIds, setCompareIds] = useState([]);

  // /explain state
  const [explanation, setExplanation] = useState('');
  const [explainLoading, setExplainLoading] = useState(false);
  const [explainError, setExplainError] = useState('');

  // /similar state
  const [similarVehicles, setSimilarVehicles] = useState([]);
  const [similarLoading, setSimilarLoading] = useState(false);
  const [similarError, setSimilarError] = useState('');

  // /compare state
  const [compareData, setCompareData] = useState(null);
  const [compareLoading, setCompareLoading] = useState(false);
  const [compareError, setCompareError] = useState('');

  // Optional "Explain the difference" state
  const [compareExplanation, setCompareExplanation] = useState('');
  const [compareExplainLoading, setCompareExplainLoading] = useState(false);
  const [compareExplainError, setCompareExplainError] = useState('');

  const predictionId = currentPrediction?.prediction_id;
  const vehicle = currentPrediction?.vehicle;

  const loadExplanation = useCallback(async () => {
    if (!predictionId) return;
    setExplainLoading(true);
    setExplainError('');
    try {
      const res = await explain(predictionId);
      setExplanation(res.explanation || '');
    } catch (err) {
      if (err.status === 503) {
        setExplainError(
          'The explanation service is unavailable right now. The prediction above still comes from the model.'
        );
      } else if (!err.status) {
        setExplainError("Can't reach the explanation service. Is the backend running?");
      } else {
        setExplainError(err.message || 'Could not generate explanation.');
      }
    } finally {
      setExplainLoading(false);
    }
  }, [predictionId]);

  const loadSimilar = useCallback(async () => {
    if (!vehicle) return;
    setSimilarLoading(true);
    setSimilarError('');
    try {
      const res = await getSimilar(vehicle, 5);
      setSimilarVehicles(res.results || []);
    } catch (err) {
      if (!err.status) {
        setSimilarError("Can't reach the backend to load similar vehicles.");
      } else {
        setSimilarError(err.message || 'Could not load similar vehicles.');
      }
    } finally {
      setSimilarLoading(false);
    }
  }, [vehicle]);

  // Task 4: load /similar and /explain in parallel when currentPrediction changes
  useEffect(() => {
    if (!predictionId || !vehicle) return;
    setCompareIds((prev) => prev.filter((id) => id !== predictionId));
    setCompareExplanation('');
    setCompareExplainError('');
    loadExplanation();
    loadSimilar();
  }, [predictionId, vehicle, loadExplanation, loadSimilar]);

  // Task 5: call /compare whenever 2+ unique predictions are selected
  useEffect(() => {
    if (!predictionId) return;
    const allIds = Array.from(new Set([predictionId, ...compareIds]));
    if (allIds.length < 2) {
      setCompareData(null);
      setCompareError('');
      setCompareExplanation('');
      setCompareExplainError('');
      return;
    }

    let cancelled = false;
    setCompareLoading(true);
    setCompareError('');
    setCompareExplanation('');
    setCompareExplainError('');

    compare(allIds)
      .then((res) => {
        if (!cancelled) setCompareData(res);
      })
      .catch((err) => {
        if (!cancelled) {
          setCompareError(
            !err.status
              ? "Can't reach the backend to compare predictions."
              : err.message || 'Could not compare predictions.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setCompareLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [predictionId, compareIds]);

  async function handleExplainDifference() {
    if (!predictionId || compareIds.length === 0) return;
    setCompareExplainLoading(true);
    setCompareExplainError('');
    try {
      const res = await explain(predictionId, {
        compare_with_prediction_ids: compareIds,
      });
      setCompareExplanation(res.explanation || '');
    } catch (err) {
      setCompareExplainError(
        err.status === 503
          ? 'The explanation service is unavailable right now.'
          : err.message || 'Could not explain the difference.'
      );
    } finally {
      setCompareExplainLoading(false);
    }
  }

  // Empty state if the user visits /results before submitting the form
  if (!currentPrediction) {
    return (
      <section className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-6">
        <div className="rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-6">
          <h1 className="text-2xl font-bold text-[#3b2418]">No Prediction Yet</h1>
          <p className="mt-2 text-sm text-[#3b2418]/80">
            Submit a vehicle on the Vehicle Form page to view its estimated turnaround time, explanation, similar vehicles, and comparisons.
          </p>
          <div className="mt-6">
            <Link
              to="/predict"
              className="inline-flex min-h-[44px] items-center justify-center rounded-md border border-[#3b2418] bg-[#3b2418] px-6 py-2.5 text-sm font-semibold text-[#f2e8da] transition-colors duration-200 hover:bg-[#f2e8da] hover:text-[#3b2418]"
            >
              Go to Vehicle Form
            </Link>
          </div>
        </div>
      </section>
    );
  }

  function toggleCompare(id) {
    setCompareIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  }

  const warnings = currentPrediction.warnings || [];

  return (
    <section className="mx-auto w-full max-w-4xl space-y-6 px-4 py-8 sm:px-6">
      {/* a. Prediction Estimate Card */}
      <div className="rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <p className="text-xs font-semibold tracking-wider text-[#3b2418]/70 uppercase">
              Estimated Turnaround Time
            </p>
            <h1 className="mt-1 text-4xl font-bold text-[#3b2418] sm:text-5xl">
              {Number(currentPrediction.predicted_turnaround_days).toFixed(1)} days
            </h1>
            {currentPrediction.range_low_days != null && currentPrediction.range_high_days != null && (
              <p className="mt-1 text-sm font-medium text-[#3b2418]">
                Likely range: {Number(currentPrediction.range_low_days).toFixed(0)}–
                {Number(currentPrediction.range_high_days).toFixed(0)} days
                {currentPrediction.range_note && (
                  <span className="block text-xs font-normal text-[#3b2418]/70">
                    {currentPrediction.range_note}
                  </span>
                )}
              </p>
            )}
            <p className="mt-1 text-xs text-[#3b2418]/70">
              This is a guide, not a guaranteed sale date.
            </p>
            <p className="mt-2 text-sm text-[#3b2418]/80">
              {vehicle.vehicle_model} &bull;{' '}
              {vehicle.vehicle_age} yrs old &bull;{' '}
              {Number(vehicle.mileage).toLocaleString()} km &bull; Asking $
              {Number(vehicle.asking_price).toLocaleString()}
            </p>
          </div>

          <Link
            to="/predict"
            className="inline-flex min-h-[44px] items-center justify-center rounded-md border border-[#3b2418] bg-[#3b2418] px-5 py-2.5 text-sm font-semibold text-[#f2e8da] transition-colors duration-200 hover:bg-[#f2e8da] hover:text-[#3b2418]"
          >
            New Prediction
          </Link>
        </div>

        {warnings.length > 0 && (
          <div className="mt-4 rounded-md border border-amber-700/30 bg-amber-100/60 p-4 text-xs text-[#3b2418]">
            <p className="font-semibold">
              This vehicle is outside the range the model was trained on, so the estimate is less reliable.
            </p>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {warnings.map((w, idx) => (
                <li key={idx}>{w}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* b. Synthetic Metrics Card */}
      {currentPrediction.metrics && (
        <div className="rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-6">
          <h2 className="text-lg font-bold text-[#3b2418]">Synthetic metrics</h2>
          <p className="mt-1 text-xs text-[#3b2418]/80">
            Measured on synthetic marketplace data (not real completed sales).
          </p>

          <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 p-4">
              <p className="text-xs font-medium text-[#3b2418]/70 uppercase">MAE</p>
              <p className="mt-1 text-2xl font-bold text-[#3b2418]">
                {currentPrediction.metrics.mae} days
              </p>
            </div>

            <div className="rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 p-4">
              <p className="text-xs font-medium text-[#3b2418]/70 uppercase">RMSE</p>
              <p className="mt-1 text-2xl font-bold text-[#3b2418]">
                {currentPrediction.metrics.rmse} days
              </p>
            </div>

            <div className="rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 p-4">
              <p className="text-xs font-medium text-[#3b2418]/70 uppercase">R²</p>
              <p className="mt-1 text-2xl font-bold text-[#3b2418]">
                {currentPrediction.metrics.r2}
              </p>
            </div>
          </div>
        </div>
      )}

      {/* c. /explain Card */}
      <div className="rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-6">
        <h2 className="text-lg font-bold text-[#3b2418]">Explanation</h2>

        {explainLoading ? (
          <p className="mt-2 animate-pulse text-sm text-[#3b2418]/80">
            Generating explanation…
          </p>
        ) : explainError ? (
          <div className="mt-2 space-y-3">
            <p className="text-sm text-red-700">{explainError}</p>
            <button
              type="button"
              onClick={loadExplanation}
              className="min-h-[40px] cursor-pointer rounded-md border border-[#3b2418] bg-[#f2e8da] px-4 py-1.5 text-xs font-semibold text-[#3b2418] transition-colors duration-200 hover:bg-[#3b2418] hover:text-[#f2e8da]"
            >
              Try again
            </button>
          </div>
        ) : (
          <p className="mt-2 whitespace-pre-line text-sm leading-relaxed text-[#3b2418]">
            {explanation}
          </p>
        )}
      </div>

      {/* d. /similar Card */}
      <div className="rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-6">
        <h2 className="text-lg font-bold text-[#3b2418]">
          Similar Vehicles (Synthetic Historical Examples)
        </h2>

        {similarLoading ? (
          <p className="mt-3 animate-pulse text-sm text-[#3b2418]/80">
            Loading similar vehicles…
          </p>
        ) : similarError ? (
          <div className="mt-3 space-y-3">
            <p className="text-sm text-red-700">{similarError}</p>
            <button
              type="button"
              onClick={loadSimilar}
              className="min-h-[40px] cursor-pointer rounded-md border border-[#3b2418] bg-[#f2e8da] px-4 py-1.5 text-xs font-semibold text-[#3b2418] transition-colors duration-200 hover:bg-[#3b2418] hover:text-[#f2e8da]"
            >
              Try again
            </button>
          </div>
        ) : similarVehicles.length === 0 ? (
          <p className="mt-3 text-sm text-[#3b2418]/80">
            No similar synthetic historical examples found.
          </p>
        ) : (
          <div className="mt-4 space-y-3">
            {similarVehicles.map((car) => (
              <div
                key={car.historical_id}
                className="flex flex-col justify-between gap-2 rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 p-4 sm:flex-row sm:items-center"
              >
                <div className="text-sm text-[#3b2418]">
                  <span className="font-semibold">{car.vehicle_model}</span> &bull;{' '}
                  {car.vehicle_age} yrs old &bull;{' '}
                  {Number(car.mileage).toLocaleString()} km &bull; Price $
                  {Number(car.last_price_sold).toLocaleString()}
                </div>
                <div className="text-sm font-bold text-[#3b2418]">
                  {car.turnaround_time} days
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* e. /compare Card */}
      <div className="rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-6">
        <h2 className="text-lg font-bold text-[#3b2418]">Compare Predictions</h2>
        <p className="mt-1 text-sm text-[#3b2418]/80">
          Pick predictions from this session to compare them side by side (fastest first).
        </p>

        {sessionPredictions.length < 2 ? (
          <p className="mt-4 text-sm text-[#3b2418]/80">
            Make at least one more prediction on the Vehicle Form page to compare vehicles side by side.
          </p>
        ) : (
          <>
            {/* Session prediction picker */}
            <div className="mt-4 flex flex-wrap gap-2">
              {sessionPredictions.map((pred, index) => {
                const isCurrent = pred.prediction_id === predictionId;
                const isSelected = isCurrent || compareIds.includes(pred.prediction_id);

                return (
                  <button
                    key={pred.prediction_id}
                    type="button"
                    onClick={() => {
                      if (!isCurrent) toggleCompare(pred.prediction_id);
                    }}
                    className={`min-h-[44px] cursor-pointer rounded-md border px-3 py-2 text-xs font-medium transition-colors duration-200 sm:text-sm ${
                      isSelected
                        ? 'border-[#3b2418] bg-[#3b2418] text-[#f2e8da]'
                        : 'border-[#3b2418]/30 bg-[#f2e8da] text-[#3b2418] hover:border-[#3b2418]'
                    }`}
                  >
                    #{sessionPredictions.length - index}: {pred.vehicle.vehicle_model} (
                    {Number(pred.predicted_turnaround_days).toFixed(1)}d)
                    {isCurrent ? ' Current' : ''}
                  </button>
                );
              })}
            </div>

            {compareLoading && (
              <p className="mt-4 animate-pulse text-sm text-[#3b2418]/80">
                Comparing predictions…
              </p>
            )}

            {compareError && (
              <p className="mt-4 text-sm text-red-700">{compareError}</p>
            )}

            {!compareLoading && !compareError && compareData?.ordered && (
              <>
                <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
                  {compareData.ordered.map((item) => {
                    const matchedSession = sessionPredictions.find(
                      (p) => p.prediction_id === item.prediction_id
                    );
                    const v = item.vehicle || matchedSession?.vehicle || {};

                    return (
                      <div
                        key={item.prediction_id}
                        className="rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 p-4"
                      >
                        <div className="flex items-baseline justify-between gap-2">
                          <h3 className="text-base font-bold text-[#3b2418]">
                            #{item.rank} {v.vehicle_model || item.label}
                          </h3>
                          <span className="text-lg font-bold text-[#3b2418]">
                            {Number(item.predicted_turnaround_days).toFixed(1)} days
                          </span>
                        </div>

                        <p className="mt-1 text-xs font-medium text-[#3b2418]/80">
                          {item.days_slower_than_fastest === 0
                            ? 'Fastest in comparison'
                            : `+${Number(item.days_slower_than_fastest).toFixed(1)} days slower than fastest`}
                        </p>

                        <div className="mt-3 space-y-1 text-xs text-[#3b2418]/90 sm:text-sm">
                          <p>Age: {v.vehicle_age} years</p>
                          <p>Mileage: {Number(v.mileage).toLocaleString()} km</p>
                          <p>Asking Price: ${Number(v.asking_price).toLocaleString()}</p>
                          <p>Listing Date: {v.listing_date}</p>
                        </div>

                        {item.prediction_id !== predictionId && matchedSession && (
                          <button
                            type="button"
                            onClick={() => onSelectPrediction(matchedSession)}
                            className="mt-4 min-h-[44px] cursor-pointer rounded-md border border-[#3b2418] bg-[#3b2418] px-4 py-2 text-xs font-semibold text-[#f2e8da] transition-colors duration-200 hover:bg-[#f2e8da] hover:text-[#3b2418]"
                          >
                            View as Main Result
                          </button>
                        )}
                      </div>
                    );
                  })}
                </div>

                {/* Optional: Explain the difference */}
                <div className="mt-4">
                  <button
                    type="button"
                    onClick={handleExplainDifference}
                    disabled={compareExplainLoading}
                    className="min-h-[40px] cursor-pointer rounded-md border border-[#3b2418] bg-[#f2e8da] px-4 py-2 text-xs font-semibold text-[#3b2418] transition-colors duration-200 hover:bg-[#3b2418] hover:text-[#f2e8da] disabled:opacity-60"
                  >
                    {compareExplainLoading ? 'Explaining difference…' : 'Explain the difference'}
                  </button>

                  {compareExplainError && (
                    <p className="mt-2 text-sm text-red-700">{compareExplainError}</p>
                  )}
                  {compareExplanation && (
                    <p className="mt-3 whitespace-pre-line rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 p-4 text-sm leading-relaxed text-[#3b2418]">
                      {compareExplanation}
                    </p>
                  )}
                </div>
              </>
            )}
          </>
        )}
      </div>
    </section>
  );
}
