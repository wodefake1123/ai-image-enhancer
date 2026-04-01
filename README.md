# AI Image Enhancer

A web application for AI-powered image enhancement and super-resolution.

## Features

- **AI Ultra Enhancement** - Powered by Clipdrop API for real AI super-resolution
- **OpenCV Enhancement** - Local image enhancement with sharpen, denoise, and upscale
- **2x Upscale** - Double image resolution using bicubic interpolation
- **Sharpen** - Enhance edges and details
- **Denoise** - Remove noise from photos

## Tech Stack

- Flask (Python Web Framework)
- OpenCV (Local Image Processing)
- Clipdrop API (AI Super-Resolution)
- Gunicorn (Production WSGI Server)

## Deployment

This app is configured for deployment on [Render.com](https://render.com).

### Required Environment Variables

- `CLIPDROP_API_KEY` - Your Clipdrop API key (optional, falls back to OpenCV if not provided)

### Deploy to Render

1. Fork this repository or connect to GitHub
2. Create a new Web Service on Render
3. Connect your GitHub repository
4. Set the build command: `pip install -r requirements.txt`
5. Set the start command: `gunicorn app:app`
6. Add environment variable: `CLIPDROP_API_KEY` (optional)

## Local Development

```bash
pip install -r requirements.txt
python app.py
```

Then open http://localhost:5000

## License

MIT
