import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Dropdown from '../components/Dropdown.jsx';
import { predictVehicle } from '../api.js';

const TODAY = new Date().toISOString().split('T')[0];

const INITIAL_FORM = {
  vehicle_model: 'Car',
  fuel_type: 'Petrol',
  transmission_type: 'Automatic',
  maintenance_history: 'Good',
  tire_condition: 'Good',
  owner_type: 'First',
  mileage: '45000',
  vehicle_age: '4',
  reported_issues: '0',
  engine_size: '1600',
  from_last_service: '90',
  service_history: '4',
  accident_history: '0',
  fuel_efficiency: '15',
  need_maintenance: '0',
  average_market_price: '22000',
  asking_price: '21500',
  listing_date: TODAY,
};

export function toApiVehicle(formData) {
  return {
    vehicle_model: formData.vehicle_model,
    mileage: parseInt(formData.mileage, 10),
    vehicle_age: parseInt(formData.vehicle_age, 10),
    reported_issues: parseInt(formData.reported_issues, 10),
    accident_history: parseInt(formData.accident_history, 10),
    maintenance_history: formData.maintenance_history,
    service_history: parseInt(formData.service_history, 10),
    from_last_service: parseInt(formData.from_last_service, 10),
    need_maintenance: Number(formData.need_maintenance) === 1 ? 1 : 0,
    fuel_type: formData.fuel_type,
    transmission_type: formData.transmission_type,
    engine_size: parseInt(formData.engine_size, 10),
    fuel_efficiency: Number(formData.fuel_efficiency),
    tire_condition: formData.tire_condition,
    owner_type: formData.owner_type,
    average_market_price: Number(formData.average_market_price),
    asking_price: Number(formData.asking_price),
    listing_date: formData.listing_date,
  };
}

export default function VehicleForm({ onPredictionCreated }) {
  const [formData, setFormData] = useState(INITIAL_FORM);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  function handleChange(name, value) {
    setFormData((prev) => ({ ...prev, [name]: value }));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const result = await predictVehicle(toApiVehicle(formData));
      onPredictionCreated(result);
      navigate('/results');
    } catch {
      setError('Something went wrong while predicting. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  const inputClass =
    'min-h-[44px] w-full rounded-md border border-[#3b2418]/20 bg-[#f2e8da]/60 px-3 py-2 text-sm text-[#3b2418] focus:border-[#3b2418] focus:outline-none';

  return (
    <section className="mx-auto w-full max-w-4xl px-4 py-8 sm:px-6">
      <div className="rounded-lg border border-[#3b2418]/20 bg-[#faf5ec] p-6">
        <h1 className="text-2xl font-bold text-[#3b2418]">Vehicle Details</h1>
        <p className="mt-1 text-sm text-[#3b2418]/80">
          Enter the vehicle information below to estimate turnaround time.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-6">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {/* Categorical dropdowns */}
            <Dropdown
              label="Vehicle Model"
              value={formData.vehicle_model}
              options={['Car', 'Van', 'SUV', 'Truck', 'Bus', 'Motorcycle']}
              onChange={(val) => handleChange('vehicle_model', val)}
            />

            <Dropdown
              label="Fuel Type"
              value={formData.fuel_type}
              options={['Petrol', 'Diesel', 'Electric']}
              onChange={(val) => handleChange('fuel_type', val)}
            />

            <Dropdown
              label="Transmission Type"
              value={formData.transmission_type}
              options={['Automatic', 'Manual']}
              onChange={(val) => handleChange('transmission_type', val)}
            />

            {/* Ordinal dropdowns */}
            <Dropdown
              label="Maintenance History"
              value={formData.maintenance_history}
              options={['Poor', 'Average', 'Good']}
              onChange={(val) => handleChange('maintenance_history', val)}
            />

            <Dropdown
              label="Tire Condition"
              value={formData.tire_condition}
              options={['Worn Out', 'Good', 'New']}
              onChange={(val) => handleChange('tire_condition', val)}
            />

            <Dropdown
              label="Owner Type"
              value={formData.owner_type}
              options={['First', 'Second', 'Third']}
              onChange={(val) => handleChange('owner_type', val)}
            />

            {/* Listing Date */}
            <div>
              <label htmlFor="listing_date" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Listing Date
              </label>
              <input
                id="listing_date"
                type="date"
                max={TODAY}
                required
                value={formData.listing_date}
                onChange={(e) => handleChange('listing_date', e.target.value)}
                className={inputClass}
              />
            </div>

            <Dropdown
              label="Needs Maintenance"
              value={formData.need_maintenance}
              options={[
                { label: 'No (0)', value: '0' },
                { label: 'Yes (1)', value: '1' },
              ]}
              onChange={(val) => handleChange('need_maintenance', val)}
            />

            {/* Numeric inputs */}
            <div>
              <label htmlFor="mileage" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Mileage (km)
              </label>
              <input
                id="mileage"
                type="number"
                min="0"
                step="1"
                required
                value={formData.mileage}
                onChange={(e) => handleChange('mileage', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="vehicle_age" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Vehicle Age (years)
              </label>
              <input
                id="vehicle_age"
                type="number"
                min="0"
                step="1"
                required
                value={formData.vehicle_age}
                onChange={(e) => handleChange('vehicle_age', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="reported_issues" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Reported Issues
              </label>
              <input
                id="reported_issues"
                type="number"
                min="0"
                step="1"
                required
                value={formData.reported_issues}
                onChange={(e) => handleChange('reported_issues', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="engine_size" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Engine Size (cc)
              </label>
              <input
                id="engine_size"
                type="number"
                step="1"
                min="0"
                required
                value={formData.engine_size}
                onChange={(e) => handleChange('engine_size', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="from_last_service" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Days From Last Service
              </label>
              <input
                id="from_last_service"
                type="number"
                min="0"
                step="1"
                required
                value={formData.from_last_service}
                onChange={(e) => handleChange('from_last_service', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="service_history" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Service History (count)
              </label>
              <input
                id="service_history"
                type="number"
                min="0"
                step="1"
                required
                value={formData.service_history}
                onChange={(e) => handleChange('service_history', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="accident_history" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Accident History (count)
              </label>
              <input
                id="accident_history"
                type="number"
                min="0"
                step="1"
                required
                value={formData.accident_history}
                onChange={(e) => handleChange('accident_history', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="fuel_efficiency" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Fuel Efficiency
              </label>
              <input
                id="fuel_efficiency"
                type="number"
                step="0.1"
                min="0"
                required
                value={formData.fuel_efficiency}
                onChange={(e) => handleChange('fuel_efficiency', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label htmlFor="average_market_price" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Average Market Price ($)
              </label>
              <input
                id="average_market_price"
                type="number"
                min="1"
                required
                value={formData.average_market_price}
                onChange={(e) => handleChange('average_market_price', e.target.value)}
                className={inputClass}
              />
              <p className="mt-1 text-xs text-[#3b2418]/70">
                Typical sold price for similar vehicles
              </p>
            </div>

            <div>
              <label htmlFor="asking_price" className="mb-1 block text-sm font-medium text-[#3b2418]">
                Asking Price ($)
              </label>
              <input
                id="asking_price"
                type="number"
                min="1"
                required
                value={formData.asking_price}
                onChange={(e) => handleChange('asking_price', e.target.value)}
                className={inputClass}
              />
            </div>
          </div>

          {error && <p className="text-sm font-medium text-red-700">{error}</p>}

          <div className="flex items-center gap-4">
            <button
              type="submit"
              disabled={loading}
              className="min-h-[44px] cursor-pointer rounded-md border border-[#3b2418] bg-[#3b2418] px-6 py-2.5 text-sm font-semibold text-[#f2e8da] transition-colors duration-200 hover:bg-[#f2e8da] hover:text-[#3b2418] disabled:opacity-60"
            >
              {loading ? <span className="animate-pulse">Loading...</span> : 'Predict Turnaround Time'}
            </button>
          </div>
        </form>
      </div>
    </section>
  );
}