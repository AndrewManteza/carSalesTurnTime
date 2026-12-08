import { useState } from 'react';
import { Link } from 'react-router-dom';

export default function Results({
  currentPrediction,
  sessionPredictions = [],
  onSelectPrediction,
}) {
  // Store IDs of session predictions selected for side-by-side comparison
  const [compareIds, setCompareIds] = useState([]);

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

  // Always include the current prediction plus any other selected session predictions, ordered fastest first
  const selectedForCompare = sessionPredictions
    .filter((p) => p.id === currentPrediction.id || compareIds.includes(p.id))
    .sort((a, b) => a.predicted_turnaround_days - b.predicted_turnaround_days);

  const fastestDays =
    selectedForCompare.length > 0
      ? selectedForCompare[0].predicted_turnaround_days
      : 0;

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
              {currentPrediction.predicted_turnaround_days} days
            </h1>
            <p className="mt-2 text-sm text-[#3b2418]/80">
              {currentPrediction.vehicle.Vehicle_Model} &bull;{' '}
              {currentPrediction.vehicle.Vehicle_Age} yrs old &bull;{' '}
              {Number(currentPrediction.vehicle.Mileage).toLocaleString()} miles &bull; Asking $
              {Number(currentPrediction.vehicle.asking_price).toLocaleString()}
            </p>
          </div>

          <Link
            to="/predict"
            className="inline-flex min-h-[44px] items-center justify-center rounded-md border border-[#3b2418] bg-[#3b2418] px-5 py-2.5 text-sm font-semibold text-[#f2e8da] transition-colors duration-200 hover:bg-[#f2e8da] hover:text-[#3b2418]"
          >
            New Prediction
          </Link>
        </div>
      </div>

      {/* b. Synthetic Metrics Card */}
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

      {/* c. /explain Card */}
      <div className="rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-6">
        <h2 className="text-lg font-bold text-[#3b2418]">Explanation</h2>
        <p className="mt-2 text-sm leading-relaxed text-[#3b2418]">
          {currentPrediction.explanation}
        </p>
      </div>

      {/* d. /similar Card */}
      <div className="rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-6">
        <h2 className="text-lg font-bold text-[#3b2418]">
          Similar Vehicles (Synthetic Historical Examples)
        </h2>

        <div className="mt-4 space-y-3">
          {currentPrediction.similar_vehicles.map((car) => (
            <div
              key={car.id}
              className="flex flex-col justify-between gap-2 rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 p-4 sm:flex-row sm:items-center"
            >
              <div className="text-sm text-[#3b2418]">
                <span className="font-semibold">{car.Vehicle_Model}</span> &bull;{' '}
                {car.Vehicle_Age} yrs old &bull;{' '}
                {Number(car.Mileage).toLocaleString()} miles &bull; $
                {Number(car.asking_price).toLocaleString()}
              </div>
              <div className="text-sm font-bold text-[#3b2418]">
                {car.Turnaround_Time} days
              </div>
            </div>
          ))}
        </div>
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
                const isCurrent = pred.id === currentPrediction.id;
                const isSelected = isCurrent || compareIds.includes(pred.id);

                return (
                  <button
                    key={pred.id}
                    type="button"
                    onClick={() => {
                      if (!isCurrent) toggleCompare(pred.id);
                    }}
                    className={`min-h-[44px] cursor-pointer rounded-md border px-3 py-2 text-xs font-medium transition-colors duration-200 sm:text-sm ${
                      isSelected
                        ? 'border-[#3b2418] bg-[#3b2418] text-[#f2e8da]'
                        : 'border-[#3b2418]/30 bg-[#f2e8da] text-[#3b2418] hover:border-[#3b2418]'
                    }`}
                  >
                    #{sessionPredictions.length - index}: {pred.vehicle.Vehicle_Model} (
                    {pred.predicted_turnaround_days}d){isCurrent ? ' — Current' : ''}
                  </button>
                );
              })}
            </div>

            {/* Side-by-side comparison: 2 columns on desktop, stacked on mobile */}
            <div className="mt-6 grid grid-cols-1 gap-4 md:grid-cols-2">
              {selectedForCompare.map((pred) => {
                const gap = pred.predicted_turnaround_days - fastestDays;

                return (
                  <div
                    key={pred.id}
                    className="rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 p-4"
                  >
                    <div className="flex items-baseline justify-between gap-2">
                      <h3 className="text-base font-bold text-[#3b2418]">
                        {pred.vehicle.Vehicle_Model}
                      </h3>
                      <span className="text-lg font-bold text-[#3b2418]">
                        {pred.predicted_turnaround_days} days
                      </span>
                    </div>

                    <p className="mt-1 text-xs font-medium text-[#3b2418]/80">
                      {gap === 0 ? 'Fastest in comparison' : `+${gap} days slower than fastest`}
                    </p>

                    <div className="mt-3 space-y-1 text-xs text-[#3b2418]/90 sm:text-sm">
                      <p>Age: {pred.vehicle.Vehicle_Age} years</p>
                      <p>Mileage: {Number(pred.vehicle.Mileage).toLocaleString()}</p>
                      <p>Asking Price: ${Number(pred.vehicle.asking_price).toLocaleString()}</p>
                      <p>Listing Date: {pred.vehicle.Date_Added}</p>
                    </div>

                    {pred.id !== currentPrediction.id && (
                      <button
                        type="button"
                        onClick={() => onSelectPrediction(pred)}
                        className="mt-4 min-h-[44px] cursor-pointer rounded-md border border-[#3b2418] bg-[#3b2418] px-4 py-2 text-xs font-semibold text-[#f2e8da] transition-colors duration-200 hover:bg-[#f2e8da] hover:text-[#3b2418]"
                      >
                        View as Main Result
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </>
        )}
      </div>
    </section>
  );
}