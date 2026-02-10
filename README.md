# Pulsar Accelerations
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