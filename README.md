# ml-app

A small API that predicts whether a breast tumour is benign, used to practise ML delivery with Jenkins.

- `GET /healthz`: is it up
- `GET /version`: which image and model are running
- `POST /predict` with `{"features": [30 numbers]}`: returns `prediction` and `probability`

The model is not in the image. Each pod downloads the version named in `ml-gitops` from Nexus and
refuses to start unless its SHA-256 matches.

## Work on it

    uv venv --python 3.13 && uv pip install --require-hashes -r requirements-dev.txt
    pytest --cov=mlapp && ruff check .

After editing `requirements.in` or `requirements-dev.in`, recompile both:

    uv pip compile --universal --python-version 3.13 --generate-hashes requirements.in -o requirements.txt
    uv pip compile --universal --python-version 3.13 --generate-hashes requirements-dev.in -o requirements-dev.txt
Lab 1 was here.
