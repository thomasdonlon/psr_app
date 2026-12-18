# Pulsar Acceleration Database (PAD)
Simple webapp built on flask and default core Python/html/javascript tools. 

## Functionality: 
- Search for pulsars out of a large database, and see if they have available accelerations. The webapp calculates all the relevant components for you. 
- Train and show a Gaussian process regression map on the acceleration data for a list of input pulsars

## Usage: 
1. Check that all required packages are installed. 

2. Go to the ATNF pulsar catalog page and download the latest version of their catalog (www.atnf.csiro.au/research/pulsar/psrcat/download.html). Unzip it and insert the psrcat_tar folder into the top directory of this repo. 

3. Then run: 
```
python app.py
```
which will run the db conversion and initialization for you.

## Published timing catalog

See [current implementation status and next steps](docs/implementation-status.md) for progress against the catalog plan.

Run the Flask app in catalog mode with `PSR_TIMING_INVENTORY` pointing to a built timing snapshot. This interface supports source-specific timing tables, aliases, citations and downloads. See the [catalog build and launch instructions](docs/catalog-web.md).

The **Coverage** tab browses discovery-roster timing gaps and exports filtered follow-up lists. See [the current snapshot launch command](docs/catalog-web.md#launch-the-latest-timing-snapshot).


The [public app production plan](docs/production-plan.md) prioritizes compiled-data display. Pulsar pages include acceleration provenance and recorded correction components, plus side-by-side timing-fit comparison. The app also browses retained compiled releases and supports paginated timing searches. Reviews remain CLI/agent workflows.
