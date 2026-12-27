# Twiggy Genie 🍽️

An AI-powered food-ordering agent that searches restaurants, checks allergen and budget constraints, manages your cart, and places orders through natural conversation.

## Live Demo
- **Frontend (Vercel):** https://twiggy-genie-theta-flame.vercel.app
- **Backend API (Render):** https://twiggy-genie-uoci.onrender.com

> **Note:** The backend runs on Render's free tier, so if it has been idle, the first request may take ~50 seconds to wake up.

## Tech Stack
- **Frontend:** React, Vite, `react-markdown` + `remark-gfm`
- **Backend:** FastAPI, Docker, Groq LLM (tool-calling agent loop)
- **Database:** Neon Postgres

## Features
- User authentication with saved city, diet, allergy, and budget preferences
- Conversational restaurant & menu search rendered as clean Markdown tables
- Allergen exclusion & budget checks before adding items to cart
- Persistent cart, order preview, and order placement with live status updates
- Expandable tool-call logs for transparent agent debugging
