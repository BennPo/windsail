# WindSail

An interactive sailing simulator driven by real meteorological data. See [WindSail_MVP.md](WindSail_MVP.md) for the project plan.

This is an educational simulation, not a tool for real navigation.

## Credits

**Wind data**
- Weather data by [Open-Meteo.com](https://open-meteo.com/), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Forecasts come from the ECMWF IFS model.

**Coastline data**
- GSHHG, the Global Self-consistent, Hierarchical, High-resolution Geography Database, from NOAA / SOEST. The data is distributed under the GNU Lesser General Public License; check the licence on the [GSHHG page](https://www.ngdc.noaa.gov/mgg/shorelines/) before redistributing it. Citation: Wessel, P., and W. H. F. Smith, *A Global Self-consistent, Hierarchical, High-resolution Shoreline Database*, J. Geophys. Res., 101, 8741-8743, 1996.

**Boat performance data**
- Boat polars are predicted performance data from the [ORC](https://orc.org/) rating system, obtained via the [jieter/orc-data](https://github.com/jieter/orc-data) project. Check the licence and terms of the source repository before redistributing the polar files.

**Software**
- [NumPy](https://numpy.org/), [pandas](https://pandas.pydata.org/), [Open-Meteo Python client](https://github.com/open-meteo/python-requests) and [requests-cache](https://requests-cache.readthedocs.io/) for the simulation backend.
- [pygame](https://www.pygame.org/) for the temporary visualiser.
