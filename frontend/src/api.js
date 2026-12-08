// Single base URL setting for when you connect the real FastAPI backend later
export const API_BASE_URL =
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

// Helper to simulate a short network delay so loading states are visible
function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/**
 * Mock POST /predict
 * Replace the body of this function with a real fetch(`${API_BASE_URL}/predict`, ...) later.
 */
export async function predictVehicle(formData) {
  await delay(500);

  const avgPrice = Number(formData.Average_Price_Sold) || 20000;
  const askingPrice = Number(formData.asking_price) || 20000;
  const priceRatio = askingPrice / avgPrice;

  // Simple placeholder calculation for mock testing only
  const estimatedDays = Math.max(
    1,
    Math.min(
      180,
      Math.round(
        15 +
          1.5 * (Number(formData.Vehicle_Age) || 0) +
          4 * (Number(formData.Reported_Issues) || 0) +
          5 * (Number(formData.Accident_History) || 0) +
          (Number(formData.Mileage) || 0) / 15000 +
          7 * (Number(formData.Need_Maintenance) || 0) +
          80 * (priceRatio - 1)
      )
    )
  );

  return {
    id: `pred-${Date.now()}`,
    createdAt: new Date().toISOString(),
    vehicle: { ...formData, Price_Ratio: Number(priceRatio.toFixed(2)) },
    predicted_turnaround_days: estimatedDays,
    metrics: {
      mae: 5.6,
      rmse: 7.04,
      r2: 0.76,
    },
    explanation: `Based on the synthetic LassoCV model, this ${formData.Vehicle_Model} is estimated to sell in about ${estimatedDays} days. Key factors include its age (${formData.Vehicle_Age} years), mileage (${formData.Mileage}), and asking price ratio (${priceRatio.toFixed(2)}). Remember: these figures are based on synthetic marketplace data, not real completed sales.`,
    similar_vehicles: [
      {
        id: 'sim-1',
        Vehicle_Model: formData.Vehicle_Model,
        Vehicle_Age: Math.max(1, Number(formData.Vehicle_Age) || 3),
        Mileage: Math.max(1000, (Number(formData.Mileage) || 40000) - 3500),
        asking_price: Math.max(3000, askingPrice - 500),
        Turnaround_Time: Math.max(1, estimatedDays - 3),
      },
      {
        id: 'sim-2',
        Vehicle_Model: formData.Vehicle_Model,
        Vehicle_Age: (Number(formData.Vehicle_Age) || 3) + 1,
        Mileage: (Number(formData.Mileage) || 40000) + 4200,
        asking_price: askingPrice + 400,
        Turnaround_Time: Math.min(180, estimatedDays + 4),
      },
      {
        id: 'sim-3',
        Vehicle_Model: formData.Vehicle_Model,
        Vehicle_Age: Math.max(1, Number(formData.Vehicle_Age) || 3),
        Mileage: (Number(formData.Mileage) || 40000) + 1200,
        asking_price: askingPrice,
        Turnaround_Time: estimatedDays,
      },
    ],
  };
}