# T&#257;whirim&#257;tea

[![Documentation Status](https://readthedocs.org/projects/skystream/badge/?version=latest)](https://readthedocs.org/projects/skystream/?badge=latest)

## Introduction
Tawhiri -> Skystream
Skystream is the name given to the next version of the CUSF Landing Prediction
Software, which will probably be different enough from the current version
(see below) to warrant a new name.

The name comes from a
[M&#257;ori](http://en.wikipedia.org/wiki/M%C4%81ori_people)
god of weather, which rather aptly
&ldquo;drove Tangaroa and his progeny into the sea &rdquo;
[(WP)](http://en.wikipedia.org/wiki/Skystream).

This repository is a fork of the original [CUSF repository](https://github.com/cuspaceflight/skystream) with the following additions:
* Docker container build scripts.
* Addition of 'reverse profile' predictions, allowing estimation of balloon launch sites.
* Addition of KML and CSV formatted responses.

### SondeHub Skystream Instance
An instance of this predictor is used within the [SondeHub](https://sondehub.org) Radiosonde and Amateur balloon tracking database and mapping system, with the main API URL available at: https://api.v2.sondehub.org/skystream  (e.g. replace http://predict.cusf.co.uk/api/v1/ in the CUSF [API documentation](https://skystream.readthedocs.io/en/latest/api.html) with https://api.v2.sondehub.org/skystream)

Please note this API is intended for use by the SondeHub and SondeHub-Amateur tracker websites, for other internal SondeHub use, and limited use by other amateur high-altitude-ballooning applications (e.g. ChaseMapper). If you intend to use this API heavily, or in a commercial setting, please [contact us](https://github.com/projecthorus/sondehub-infra/wiki#contacts) to discuss options. Heavy use of this API may result in it rate limiting or IP blocks. 


## More information

Please see the [CUSF wiki](http://www.cusf.co.uk/wiki/), which contains pages
on [Skystream](http://www.cusf.co.uk/wiki/skystream:start) and [prediction in
general](http://www.cusf.co.uk/wiki/landing_predictor).

[More detailed API and setup documentation](http://skystream.cusf.co.uk/).

## Setup

### Predictor

…is written for Python 3 (>3.6, due to the use of f-strings) and needs Cython:

```bash
$ virtualenv venv
$ source venv/bin/activate
$ pip install -r requirements.txt
$ python setup.py build_ext --inplace
```

The last line (re-)builds the Cython extensions, and needs to be run again
after modifying any `.pyx` files.

> **Note for Python ≥3.12:** The `ruaumoko` and `magicmemoryview` dependencies
> use pre-generated C code incompatible with newer setuptools build isolation.
> Use `--no-build-isolation`:
> ```bash
> $ pip install setuptools wheel Cython
> $ pip install --no-build-isolation -r requirements.txt
> $ python setup.py build_ext --inplace
> ```

Run with:
```bash
$ skystream-webapp runserver
```

### Downloader

The downloader was written before Python had good cooperative concurrency
support, and so is instead a [separate
application](https://github.com/cuspaceflight/skystream-downloader) in OCaml.

A containerised version of skystream-downloader, intended for use within the [SondeHub system](https://github.com/projecthorus/sondehub-infra/wiki) is available here: https://github.com/projecthorus/skystream-downloader-container/

## Docker

### Build

```bash
docker build -t skystream .
```

### Run

Run the web API on port 8000:

```bash
docker run -p 8000:8000 skystream
```

With a local data directory mounted (for GFS weather model data):

```bash
docker run -p 8000:8000 -v ./data:/srv/skystream-datasets skystream
```

### Docker Compose

The included `docker-compose.yml` runs the full stack (downloader, predictor API, nginx reverse proxy):

```bash
docker-compose up
```

## Frontend (separate_frontend)

A standalone single-page frontend app built with Vite + vanilla JS + Leaflet.
It connects to the Skystream API and provides Weather, Prediction, and Best Launch Sites tabs.

### Run (development)

```bash
cd separate_frontend
npm install
npm run dev
```

Opens at `http://localhost:4000`. API requests are proxied to `http://localhost:5000`.

### Build (production)

```bash
cd separate_frontend
npm run build
```

Static files are output to `separate_frontend/dist/`.

### Deploy (Cloudflare Pages)

1. Go to **Cloudflare Dashboard → Pages → Create a project**
2. Connect your Git repository (or use **Direct Upload**)
3. Configure build settings:

   | Setting          | Value                                      |
   |------------------|--------------------------------------------|
   | Build command    | `cd separate_frontend && npm install && npm run build` |
   | Build output     | `separate_frontend/dist`                   |
   | Root directory   | *(leave empty / project root)*             |

4. Click **Save and Deploy**

### Deploy (Netlify)

- **Base directory:** `separate_frontend`
- **Build command:** `npm run build`
- **Publish directory:** `dist`

### Deploy (Vercel)

- **Framework preset:** Vite
- **Root directory:** `separate_frontend`
- **Build command:** `npm run build`
- **Output directory:** `dist`

### API proxy note

In production (Cloudflare Pages, etc.), the frontend expects the Skystream API
at the same origin under `/api/v1/`. If your API is hosted elsewhere, update
`src/api.js` or set up a rewrite rule in your hosting platform.

## License

Skystream is Copyright 2014 (see AUTHORS & individual files) and licensed under
the [GNU GPL 3](http://gplv3.fsf.org/) (see LICENSE).
