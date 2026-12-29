# Inbox Assistant

Turn customer emails into a table of name, request and urgency. Anything uncertain is flagged for a person.

![Screenshot](screenshot.png)

## What it does

- Reads emails saved as `.txt` files
- Works with simple rules, or with a free AI model on your own computer through [Ollama](https://ollama.com)
- Checks every AI answer: the name and request must appear word for word in the email
- Falls back to the rules if the model fails, and says so

## How it works

The model only suggests. `check()` in `inbox_assistant/core.py` decides whether to accept the answer, so an invented name or request is flagged. `model.py` sends the email to Ollama and asks for a fixed JSON shape.

## Using the AI model

Install Ollama, run `ollama pull llama3.2`, then choose "Local AI model" in the app.

## Limits

- English emails only; the rules expect a sign-off such as "Thanks, Name"
- Tests use a stand-in for Ollama, so accuracy with a real model has not been measured yet

## Run it

```bash
pip install -r requirements.txt
streamlit run app.py
```

Try it with the files in samples/.

## Test it

```bash
pip install pytest
python -m pytest
```

Built with help from AI coding tools.
