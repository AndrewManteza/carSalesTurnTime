export default function About() {
  return (
    
    <section className="w-full bg-[#f2e8da] text-[#3b2418]">
              {/* Full-width Lambton College banner image */}
      <div className="w-full overflow-hidden border-t border-[#3b2418]/20">
        <img
          src="/lambton-college.jpg"
          alt="Lambton College campus"
          className="h-56 w-full object-cover object-center sm:h-72 md:h-96"
        />
      </div>
      {/* Top editorial section: "About Us" on the left, lead-in + 2 text columns on the right */}
      <div className="mx-auto max-w-6xl px-4 py-12 sm:px-8 md:py-16">
        <div className="grid grid-cols-1 gap-8 md:grid-cols-3 md:gap-12">
          {/* Left column: Page title */}
          <div>
            <h1 className="text-4xl font-light tracking-tight text-[#3b2418] sm:text-5xl">
              About Us
            </h1>
          </div>

          {/* Right column: Lead sentence + 2-column body text */}
          <div className="space-y-6 md:col-span-2">
            <p className="text-sm font-semibold leading-relaxed text-[#3b2418] sm:text-base">
              The Car Sale Turnaround-Time Predictor is a group project built by students at Lambton College to estimate how many days a used vehicle may take to sell after listing.
            </p>

            <div className="grid grid-cols-1 gap-6 text-sm leading-relaxed text-[#3b2418]/90 sm:grid-cols-2">
              <p>
                Our system follows one core rule: <strong>Lasso predicts, the LLM explains.</strong> A trained scikit-learn LassoCV model generates every turnaround-time estimate, while a FastAPI backend validates inputs and stores predictions in PostgreSQL. Google Gemini then explains each prediction in plain language using deterministic backend tools that are never changing or re-estimating the number.
              </p>

              <p>
                Please note an important limitation: the target variable (<code className="rounded bg-[#faf5ec] px-1 py-0.5 text-xs">Turnaround_Time</code>) is synthetic, generated from a linear formula plus random noise. Model metrics and comparable vehicles represent synthetic marketplace examples rather than real completed dealership sales.
              </p>
            </div>
          </div>
        </div>
      </div>


    </section>
  );
}