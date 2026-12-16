
export type ChatMessage = {
  id: string;
  role: "user" | "assistant";
  content: string;
};

const delay = (ms: number) =>
  new Promise((resolve) => setTimeout(resolve, ms));

export async function generateDemoReply(
  prompt: string
): Promise<string> {
  await delay(1100);

  const question = prompt.toLowerCase();

  if (
    question.includes("pm2.5") ||
    question.includes("pm 2.5") ||
    question.includes("pm10") ||
    question.includes("particulate")
  ) {
    return `Understanding particulate matter

PM2.5 refers to airborne particles with a diameter of 2.5 micrometres or smaller. PM10 refers to particles with a diameter of 10 micrometres or smaller.

Why does this matter?

• PM2.5 can penetrate deep into the respiratory system and is associated with greater health risks.
• PM10 includes larger inhalable particles such as dust and some pollen.
• Both are commonly measured in µg/m³.

How to interpret the readings:
Higher concentrations generally indicate greater particulate pollution. The duration of exposure and individual vulnerability also matter.

DATA STATUS: This is a general scientific explanation, not a live measurement from an AtmosIQ station.`;
  }

  if (
    question.includes("firewatch") ||
    question.includes("fire detection") ||
    question.includes("satellite fire")
  ) {
    return `Understanding AtmosIQ FireWatch

FireWatch is designed to help investigate satellite-based fire detections.

A satellite detection can indicate a thermal anomaly consistent with a possible fire.

Important distinctions:

• A detection does not automatically prove crop-residue burning.
• Satellite observations can have uncertainty and spatial limitations.
• A nearby detection does not establish that it caused a local pollution increase.
• Wind direction, timing and pollutant measurements are useful additional evidence.

DATA STATUS: The live FireWatch event feed is not connected in this frontend demonstration.`;
  }

  if (
    question.includes("forecast") ||
    question.includes("48-hour") ||
    question.includes("48 hour") ||
    question.includes("tomorrow")
  ) {
    return `Understanding atmospheric forecasts

Atmospheric forecasts estimate how pollution levels may change over a future period.

A useful 48-hour forecast should consider:

• Recent pollutant observations.
• Historical pollution patterns.
• Wind speed and direction.
• Temperature and atmospheric stability.
• Model uncertainty.

Remember: A prediction is not a measurement. Forecasts can differ from actual atmospheric conditions.

DATA STATUS: AtmosIQ's live forecast endpoint has not been connected to this chat yet.`;
  }

  if (
    question.includes("source") ||
    question.includes("cause") ||
    question.includes("pollution")
  ) {
    return `Investigating possible pollution sources

Air pollution can come from several overlapping sources:

1. Transport — vehicle exhaust and road activity.
2. Industry — industrial processes and fuel combustion.
3. Dust — construction, exposed soil and resuspended road dust.
4. Biomass burning — vegetation and agricultural residue burning.
5. Domestic activity — cooking and household fuel use.

Identifying a likely source requires more than observing a high AQI value.

AtmosIQ can investigate pollutant trends alongside wind conditions, satellite detections and surrounding activity. These signals should be treated as evidence of possible contributors, not automatic proof of causation.

DATA STATUS: No live source-attribution analysis is connected yet.`;
  }

  if (
    question.includes("compare") ||
    question.includes("bengaluru") ||
    question.includes("bangalore") ||
    question.includes("mumbai") ||
    question.includes("delhi")
  ) {
    return `City comparison

I can help compare Indian cities using:

• AQI and pollutant concentrations.
• PM2.5 and PM10 trends.
• Monitoring station observations.
• Historical patterns.
• Forecast estimates.

However, the live city-wise AtmosIQ data connection is not available in this frontend demonstration.

I don't want to invent readings or declare one city cleaner than another without comparable measurements.

Once the backend is connected, I can provide a data-backed comparison with station names, timestamps and measurement units.`;
  }

  if (
    question.includes("analyse") ||
    question.includes("analyze") ||
    question.includes("current air quality") ||
    question.includes("today")
  ) {
    return `Atmospheric analysis

I can analyse a city's air quality using:

• AQI and its associated category.
• PM2.5 and PM10 concentrations.
• Other available pollutant measurements.
• Station location and observation timestamp.
• Recent trends and meteorological conditions.

At the moment, the live AtmosIQ monitoring API is not connected to this assistant.

Please note: I cannot verify current conditions or provide a live AQI reading yet. Once your teammate connects the backend, I'll use actual station observations rather than sample values.`;
  }

  return `I'm AtmosIQ Intelligence, your atmospheric analysis assistant.

I can help explain:

• Air quality and pollutant measurements.
• PM2.5 and PM10.
• Atmospheric pollution patterns.
• 48-hour forecasting.
• Satellite fire detections.
• Possible pollution sources.
• Practical air-quality precautions.

I'm currently running in frontend demonstration mode. General scientific explanations are available, but live AtmosIQ readings and AI-powered analysis will become available after the backend integration.`;
}
