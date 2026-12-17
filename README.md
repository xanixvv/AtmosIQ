AtmosIQ – Environmental Intelligence Platform (Team: Alchemist - Team no. 01, Names: Kevin M Kurian, Shalini V)

1. Project Overview and Description
AtmosIQ is an environmental intelligence platform focused on air quality in India which brings together air-quality observations, satellite-based hotspot detection, historical analysis and environmental insights into one platform.
Air pollution is a major environmental and public health concern. However, environmental data is often scattered across different platforms, and raw pollutant readings can be difficult for ordinary people to interpret. Historical pollution patterns and satellite observations are also not always connected.
AtmosIQ aims to bridge this gap by transforming environmental data into meaningful and understandable insights.
The platform currently covers six monitoring stations across six major Indian cities namely: Delhi, Bengaluru, Mumbai, Kolkata, Hyderabad and Chennai.

2. Key Functionalities
Air Quality Dashboard
- It displays available PM2.5 and PM10 observations from six monitoring stations.
- It provides an overview of air-quality conditions across selected Indian cities.
- It helps users explore environmental conditions through an interactive interface.

Historical Analysis
- It allows users to explore historical pollutant concentrations.
- It helps identify changes and patterns in air pollution over time.
- It makes historical environmental observations easier to interpret.

FireWatch
- Uses NASA FIRMS satellite data to identify potential thermal hotspots.
- Helps visualise hotspot locations around selected monitoring stations.
- Provides additional environmental context through satellite observations.

Human Impact
- Explains the possible implications of environmental conditions on people.
- Connects air-quality information with everyday environmental awareness.
- Helps users understand why pollutant levels matter beyond numerical readings.

AI Chatbot
- Powered by the Google Gemini API.
- Allows users to ask questions about air quality and information available through AtmosIQ.
- Uses relevant platform context to provide more meaningful responses.

Forecasting Research
- Includes machine-learning experiments exploring 48-hour PM2.5 and PM10 predictions.
- Evaluates approaches such as Persistence, Random Forest, XGBoost and LightGBM.
- Provides a foundation for future production-ready forecasting.

Project Procedure and Workflow
Step 1: Data Collection
The platform uses multiple external data sources:
- XKDR: Provides historical and latest available air-quality observations.
- NASA FIRMS: Provides satellite-based thermal-anomaly detections.
- Open-Meteo: Provides weather information used in the forecasting architecture.

Step 2: Backend Processing
- The backend is developed using Python and FastAPI.
- It communicates with external APIs to retrieve available environmental data.
- The data is processed and organised for frontend consumption.
- Historical observations and satellite detections are prepared for analysis and display.

Step 3: Data Analysis and Intelligence
- Historical pollutant observations are used to explore air-quality trends.
- NASA FIRMS detections are filtered and analysed to identify potential hotspots.
- Machine-learning models are trained and evaluated for forecasting research.
- Google Gemini is integrated to the AI chatbot.

Step 4: Frontend Integration
- The processed information is delivered to the frontend through backend API endpoints.
- Next.js and React are used to build the user interface.
- Data is presented through dashboards, visualisations and dedicated insight pages.

Step 5: User Interaction
Users can interact with AtmosIQ and:
- Explore air-quality observations.
- Analyse historical pollutant trends.
- View potential satellite-detected hotspots.
- Understand possible human and environmental implications.
- Ask questions through the AI chatbot.

Workflow Summary
External Data Sources ->  FastAPI Backend -> Data Processing and Analysis ->  Next.js Frontend -> Environmental Insights

4. Setup and Installation Instructions
- Git
- Node.js and npm
- Python 3.10 or later

Frontend - Next.js, React 
Backend - Python, FastAPI 
Data Processing - Pandas, NumPy
Machine Learning - XGBoost, Random Forest, LightGBM
AI Integration - Google Gemini API 
Air Quality Data - XKDR 
Satellite Data - NASA FIRMS
Weather Data - Open-Meteo 
Backend Deployment - Railway 
Frontend Deployment - Vercel 

Live Deployment
- Website: https://atmos-iq-ten.vercel.app/
- Backend API: https://atmosiq-production.up.railway.app/
- Latest Air Quality API: https://atmosiq-production.up.railway.app/api/air-quality/latest

This is a [Next.js](https://nextjs.org) project bootstrapped with [`create-next-app`](https://nextjs.org/docs/app/api-reference/cli/create-next-app).

## Getting Started

First, run the development server:

```bash
npm run dev
# or
yarn dev
# or
pnpm dev
# or
bun dev
```

Open [http://localhost:3000](http://localhost:3000) with your browser to see the result.

You can start editing the page by modifying `app/page.tsx`. The page auto-updates as you edit the file.

This project uses [`next/font`](https://nextjs.org/docs/app/building-your-application/optimizing/fonts) to automatically optimize and load [Geist](https://vercel.com/font), a new font family for Vercel.

## Learn More

To learn more about Next.js, take a look at the following resources:

- [Next.js Documentation](https://nextjs.org/docs) - learn about Next.js features and API.
- [Learn Next.js](https://nextjs.org/learn) - an interactive Next.js tutorial.

You can check out [the Next.js GitHub repository](https://github.com/vercel/next.js) - your feedback and contributions are welcome!

## Deploy on Vercel

The easiest way to deploy your Next.js app is to use the [Vercel Platform](https://vercel.com/new?utm_medium=default-template&filter=next.js&utm_source=create-next-app&utm_campaign=create-next-app-readme) from the creators of Next.js.

Check out our [Next.js deployment documentation](https://nextjs.org/docs/app/building-your-application/deploying) for more details.
