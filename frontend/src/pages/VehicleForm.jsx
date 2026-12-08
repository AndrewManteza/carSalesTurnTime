import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import Dropdown from '../components/Dropdown.jsx';
import { predictVehicle } from '../api.js';

const TODAY = new Date().toISOString().split('T')[0];

const INITIAL_FORM = {
  Vehicle_Model: 'Car',
  Fuel_Type: 'Petrol',
  Transmission_Type: 'Automatic',
  Maintenance_History: 'Good',
  Tire_Condition: 'Good',
  Owner_Type: 'First',
  Mileage: '45000',
  Vehicle_Age: '4',
  Reported_Issues: '0',
  Engine_Size: '2.0',
  From_last_service: '90',
  Service_History: '4',
  Accident_History: '0',
  Fuel_Efficiency: '30',
  Need_Maintenance: '0',
  Average_Price_Sold: '22000',
  asking_price: '21500',
  Date_Added: TODAY,
};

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
      const result = await predictVehicle(formData);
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
          Enter the vehicle information below to estimate turnaround time (using placeholder mock data for now).
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-6">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {/* Categorical dropdowns */}
            <Dropdown
              label="Vehicle Model"
              value={formData.Vehicle_Model}
              options={['Car', 'Van', 'SUV', 'Truck', 'Bus', 'Motorcycle']}
              onChange={(val) => handleChange('Vehicle_Model', val)}
            />

            <Dropdown
              label="Fuel Type"
              value={formData.Fuel_Type}
              options={['Petrol', 'Diesel', 'Electric', 'Hybrid']}
              onChange={(val) => handleChange('Fuel_Type', val)}
            />

            <Dropdown
              label="Transmission Type"
              value={formData.Transmission_Type}
              options={['Automatic', 'Manual']}
              onChange={(val) => handleChange('Transmission_Type', val)}
            />

            {/* Ordinal dropdowns */}
            <Dropdown
              label="Maintenance History"
              value={formData.Maintenance_History}
              options={['Poor', 'Average', 'Good']}
              onChange={(val) => handleChange('Maintenance_History', val)}
            />

            <Dropdown
              label="Tire Condition"
              value={formData.Tire_Condition}
              options={['Worn Out', 'Good', 'New']}
              onChange={(val) => handleChange('Tire_Condition', val)}
            />

            <Dropdown
              label="Owner Type"
              value={formData.Owner_Type}
              options={['First', 'Second', 'Third']}
              onChange={(val) => handleChange('Owner_Type', val)}
            />

            {/* Listing Date (any date) */}
            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">
                Listing Date
              </label>
              <input
                type="date"
                max={TODAY}
                required
                value={formData.Date_Added}
                onChange={(e) => handleChange('Date_Added', e.target.value)}
                className={inputClass}
              />
            </div>

            <Dropdown
              label="Needs Maintenance"
              value={formData.Need_Maintenance}
              options={[
                { label: 'No (0)', value: '0' },
                { label: 'Yes (1)', value: '1' },
              ]}
              onChange={(val) => handleChange('Need_Maintenance', val)}
            />

            {/* Numeric inputs */}
            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Mileage</label>
              <input
                type="number"
                min="0"
                required
                value={formData.Mileage}
                onChange={(e) => handleChange('Mileage', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Vehicle Age (years)</label>
              <input
                type="number"
                min="0"
                required
                value={formData.Vehicle_Age}
                onChange={(e) => handleChange('Vehicle_Age', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Reported Issues</label>
              <input
                type="number"
                min="0"
                required
                value={formData.Reported_Issues}
                onChange={(e) => handleChange('Reported_Issues', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Engine Size (L)</label>
              <input
                type="number"
                step="0.1"
                min="0"
                required
                value={formData.Engine_Size}
                onChange={(e) => handleChange('Engine_Size', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Days From Last Service</label>
              <input
                type="number"
                min="0"
                required
                value={formData.From_last_service}
                onChange={(e) => handleChange('From_last_service', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Service History (count)</label>
              <input
                type="number"
                min="0"
                required
                value={formData.Service_History}
                onChange={(e) => handleChange('Service_History', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Accident History (count)</label>
              <input
                type="number"
                min="0"
                required
                value={formData.Accident_History}
                onChange={(e) => handleChange('Accident_History', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Fuel Efficiency</label>
              <input
                type="number"
                step="0.1"
                min="0"
                required
                value={formData.Fuel_Efficiency}
                onChange={(e) => handleChange('Fuel_Efficiency', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Average Price Sold ($)</label>
              <input
                type="number"
                min="1"
                required
                value={formData.Average_Price_Sold}
                onChange={(e) => handleChange('Average_Price_Sold', e.target.value)}
                className={inputClass}
              />
            </div>

            <div>
              <label className="mb-1 block text-sm font-medium text-[#3b2418]">Asking Price ($)</label>
              <input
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