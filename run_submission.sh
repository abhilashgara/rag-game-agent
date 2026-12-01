#!/bin/bash

# RAG Game Agent - Udacity Submission Execution Script
# This script runs both notebooks end-to-end and captures outputs

set -e

echo "╔════════════════════════════════════════════════════════════════════════════╗"
echo "║                    RAG GAME AGENT - SUBMISSION EXECUTION                   ║"
echo "╚════════════════════════════════════════════════════════════════════════════╝"
echo ""

# Check if .env file exists
if [ ! -f .env ]; then
    echo "⚠️  ERROR: .env file not found!"
    echo ""
    echo "Please create .env file with:"
    echo "  ANTHROPIC_API_KEY=your-api-key"
    echo "  TAVILY_API_KEY=your-tavily-key"
    echo ""
    exit 1
fi

echo "✅ Environment file found"
echo ""

# Check if requirements are installed
echo "Checking dependencies..."
python3 -c "import chromadb; import anthropic; import tavily" 2>/dev/null
if [ $? -eq 0 ]; then
    echo "✅ All dependencies installed"
else
    echo "Installing dependencies..."
    pip install -q -r requirements.txt
fi

echo ""
echo "════════════════════════════════════════════════════════════════════════════"
echo "STEP 1: Running Udaplay_01_starter_project.ipynb (RAG Module)"
echo "════════════════════════════════════════════════════════════════════════════"
echo ""

# Run Part 1 with jupyter nbconvert
jupyter nbconvert --to notebook --execute \
    --ExecutePreprocessor.timeout=300 \
    --output=Udaplay_01_starter_project.ipynb \
    Udaplay_01_starter_project.ipynb

if [ $? -eq 0 ]; then
    echo "✅ Part 1 executed successfully"
else
    echo "❌ Part 1 execution failed"
    exit 1
fi

echo ""
echo "════════════════════════════════════════════════════════════════════════════"
echo "STEP 2: Running Udaplay_02_starter_project.ipynb (Agent & Tools)"
echo "════════════════════════════════════════════════════════════════════════════"
echo ""

# Run Part 2 with jupyter nbconvert
jupyter nbconvert --to notebook --execute \
    --ExecutePreprocessor.timeout=600 \
    --output=Udaplay_02_starter_project.ipynb \
    Udaplay_02_starter_project.ipynb

if [ $? -eq 0 ]; then
    echo "✅ Part 2 executed successfully"
else
    echo "❌ Part 2 execution failed"
    exit 1
fi

echo ""
echo "════════════════════════════════════════════════════════════════════════════"
echo "✅ EXECUTION COMPLETE"
echo "════════════════════════════════════════════════════════════════════════════"
echo ""
echo "Next steps:"
echo "1. Review the notebook outputs:"
echo "   - Udaplay_01: Should show 15 games loaded"
echo "   - Udaplay_02: Should show query reasoning and tool outputs"
echo ""
echo "2. Commit and push the changes:"
echo "   git add Udaplay_*.ipynb"
echo "   git commit -m 'Execute notebooks with fresh outputs'"
echo "   git push origin fix/udacity-provided-games"
echo ""
echo "3. Submit to Udacity"
echo ""
