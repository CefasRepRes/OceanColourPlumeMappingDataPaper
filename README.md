# This repository supports the FUI plume data paper focusing on mapping ocean colour derived plume in the northwest European shelf

The link to the paper is here: (TO ADD)

**Contributors:** Tiago Silva, Lenka Fronkova

## Processing workflow

Run the stages in the order shown below. The first three stages prepare and process individual satellite scenes; the final stage aggregates the resulting daily Forel–Ule Index (FUI) values over a chosen period.

| Stage | Purpose | Main scripts |
| --- | --- | --- |
| **1. Download satellite data** | Retrieve OLCI or products from EUMETSAT (please note that MERIS download is not included here. For more information see the paper above). | `download_eumetsat.py`, `download_eumetsat.sh` |
| **2. Extract downloaded products** | Unzip the downloaded products and delete the .zip file. | `unzip_delete.py`, `unzip_delete.sh` |
| **3. Atmospheric correction, FUI calcualtion and regridding the FUI outputs to a regular spatial grid** | Apply POLYMER atmospheric correction, calculate FUI and regrid outputs. | `batch_polymer_fu_regrid.sh`, `polymer_fu_regrid.sh`, `polymer_fu_regrids.py`, `regrid_utils.py` |
| **4. Temporal aggregation and statistics** | Aggregate daily FUI outputs for a selected period (e.g. monthly) and calculate summary statistics. | `calc_time_stats.py`, `cal_time_stats.sh` |

> **Note:** Script names are reproduced as supplied. Check the filenames in your local clone before running commands.

## Prerequisites

- Access to a Bash shell environment capable of running the `.sh` scripts. These wrappers were written to be submitted to the scheduler system SLURM on the High Perforormance Computing cluster [JASMIN](www.jasmin.ac.uk) but should run on any Linux system; inspect their paths, environment activation and scheduler directives before execution. The `module load` commands are specific to the JASMIN environments and can be removed or modified on other systems.
- An **EUMETSAT Data Store account** and API credentials for downloading products.
- conda/mamba package manager
- Install packages with conda. If adding to an existing environmnet use
```
    conda env update --name <existing-env-name> --file environment.yml
    conda activate <existing-env-name>
```
Alternatively, if you want to create a separate environment, `fui-plume`, use
````
    conda env create --file environment.yml
    conda activate fui-plume
````
- An installed and working version of **[POLYMER](https://www.hygeos.com/polymer)** atmospheric correction in the Python environment used for Stage 3. In the paper above, we use Polymer version 4.14.
- The **[FUME](https://github.com/CefasRepRes/FUME)** Python implementation for computing the Forel–Ule Index. Install package `FUME` with git clone and pip install as per repository instructions.
- Sufficient disk space for downloaded archives, extracted scenes and processed outputs.

## Stage 1: Download satellite products

**Scripts:** `download_eumetsat.py` and `download_eumetsat.sh`

### 1.1 Create EUMETSAT credentials

1. Register for an account with the [EUMETSAT Data Store](https://data.eumetsat.int/).
2. Create or retrieve your API **consumer key** and **consumer secret** in your EUMETSAT account.
3. Populate the local `credentials_eumetsat.csv` file with these values, following the field names and layout expected by `download_eumetsat.py`.
4. Follow the accompanying video **“EUMESAT API Key and secret access”** for guidance on obtaining the credentials (https://www.youtube.com/watch?v=Wm33FhbZhF4).


### 1.2 Configure the download

Review the Python script and shell wrapper for date range, destination directory, input paths and any environment-specific settings before launching the job.

The download code currently selects an EUMETSAT collection according to the requested start date:

```python
if dtstart >= datetime.datetime.strptime('2024-07-26', '%Y-%m-%d'):
    collection = 'EO:EUM:DAT:0409'
else:
    collection = 'EO:EUM:DAT:0885'
```

**To use different collections**, change the collection identifiers and selection logic in the download Python script (referred to as `download_eumetsata.py`). You will find more information on the EUMETSAT up to date datasets here[https://user.eumetsat.int/data-access/data-store]

## Stage 2: Unzip and prepare downloaded data

**Scripts:** `unzip_delete.py`, invoked through `unzip_delete.sh`

Configure the following paths in the script or shell wrapper, as appropriate:

- **Input directory:** Directory containing the downloaded OLCI or MERIS product archives.
- **Output directory:** Directory where extracted products should be written.

## Stage 3: POLYMER atmospheric correction, FUI calculation and regridding

**Entry point:** `batch_polymer_fu_regrid.sh`

**Called scripts and dependencies:**

- `polymer_fu_regrid.sh`: Shell wrapper for processing.
- `polymer_fu_regrids.py`: Python processing script.
- `regrid_utils.py`: Supporting regridding functions required by the processing code.
- **FUME**: Forel–Ule Index computation, provided by [FUME](https://github.com/CefasRepRes/FUME).
- **POLYMER**: Atmospheric-correction software, which must be installed and accessible in the Python environment used by the job.


## Stage 4: Temporal aggregation and summary statistics

**Scripts:** `calc_time_stats.py`, invoked through `cal_time_stats.sh`

This stage aggregates the **daily FUI values** produced by Stage 3 over a user-selected period, such as a **calendar month**, and calculates summary statistics, including:

- Aggregated FUI summary statistics for the selected period.
- **Standard deviation**, describing variability among the observations used in the aggregation.
- **Standard error**, describing the uncertainty of the estimated mean under the assumptions of the calculation.

## Processing summary:

```text
EUMETSAT Data Store
        |
        v
1. download_eumetsat.sh -> download_eumetsat.py
        |
        v
2. unzip_delete.sh -> unzip_delete.py
        |
        v
3. batch_polymer_fu_regrid.sh
        -> polymer_fu_regrid.sh
        -> polymer_fu_regrids.py
           + POLYMER
           + FUME
           + regrid_utils.py
        |
        v
4. cal_time_stats.sh -> calc_time_stats.py
        |
        v
Period-aggregated FUI and summary statistics
```

## External software and resources

- [EUMETSAT Data Store](https://data.eumetsat.int/): Satellite-product access and API credentials.
- [EUMDAC](https://pypi.org/project/eumdac/): Python client used for EUMETSAT Data Store access.
- [POLYMER](https://www.hygeos.com/polymer): Atmospheric correction for ocean-colour imagery.
- [FUME](https://github.com/CefasRepRes/FUME): Python Forel–Ule Index calculation.

## License

This repository is licensed under the Open Government Licence v3.0 (OGL-UK-3.0).
© Crown copyright.
Unless otherwise stated, the materials in this repository are available for reuse under the terms of the Open Government Licence v3.0.
For more information, please see here: https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/.

