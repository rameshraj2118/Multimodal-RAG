#!/bin/bash
echo "Demo: Start docker-compose and then run an example query:"
echo "  docker-compose up --build -d"
echo "  sleep 10"
echo "  curl -X POST http://localhost:8000/query -H 'Content-Type: application/json' -d '{"query":"Hello"}'"
