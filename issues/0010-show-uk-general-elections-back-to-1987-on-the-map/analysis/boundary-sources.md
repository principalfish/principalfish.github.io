# Boundary shape sources (checked 2026-12-28)

All files below were downloaded and opened. None is in the repo. No sign-up or
request form was needed for any of them.

## Verdict

| Elections | Seats | Shapes | Verdict |
|-|-|-|-|
| 1987 | 650 | parlconst 1983 set; Scotland better from the Boundary Commission for Scotland | Found, usable |
| 1992 | 651 | The 1987 map with three seats changed (recipe below) | Found, usable; needs a small build step |
| 1997, 2001 | 659 | ONS December 2001 for Great Britain; parlconst 1997 for Northern Ireland | Found, usable |
| 2005 | 646 | ONS December 2005 for Great Britain; parlconst 1997 for Northern Ireland | Found, usable |

## Sources

### ONS: Westminster Parliamentary Constituencies (2001 and 2005) Boundaries GB BFE

- Record: https://www.data.gov.uk/dataset/c6f9c53b-e2ba-487f-925e-0d8e8064651a/westminster-parliamentary-constituencies-2001-and-2005-boundaries-gb-bfe
- File (96 MB zip): https://www.arcgis.com/sharing/rest/content/items/96a1a87c2ed04eef928242c0817d8e0a/data
- Two shapefiles, British National Grid. 2001: 641 seats. 2005: 628 seats. Great
  Britain only; with 18 Northern Ireland seats these make 659 and 646.
- Terms (https://www.ons.gov.uk/methodology/geography/licences): "Digital boundary
  products and reference maps are supplied under the Open Government Licence", with
  re-use "whether commercially or privately ... freely without a specific application".
- Credit: "Source: Office for National Statistics licensed under the Open Government
  Licence v.3.0" and "Contains OS data © Crown copyright and database right [year]".

### parlconst.org

- Pages: https://www.parlconst.org/constituency-maps and /england/1983, /wales/1983,
  /scotland/1983, /northern-ireland/1983, and the same for 1997 (Scotland also 2005).
- GeoJSON in longitude/latitude, one uMap layer per map, at
  `https://umap.openstreetmap.fr/en/datalayer/<map>/<layer>/`:

| Area | 1983 map / layer | Seats | 1997 map / layer | Seats |
|-|-|-|-|-|
| England south | 956674 / bc233995-6f57-473c-9c6e-effcf5f0d410 | 260 | 956685 / 1a033800-1774-429b-9db8-473467a0b9c8 | 264 |
| England midlands | 958242 / a83ff298-41dd-42c4-bfad-9b09d2c80c43 | 100 | 958244 / df2b4de6-fc1c-4d0f-a046-8db0090ed324 | 103 |
| England north | 967565 / 26fbf30f-4d83-410b-a6f3-14aec6c7ac76 | 163 | 967570 / f705b5ae-c642-4b5e-8e9d-2028c62657ab | 162 |
| Wales | 885986 / c692b265-d6ec-452a-ab86-5a6d5b5584bf | 38 | 885990 / 6106eef1-c7c0-449e-96ab-1a7982fee656 | 40 |
| Scotland | 918253 / c7bc5e83-b4ff-42db-ab9c-b382201719ca | 72 | 918262 / 05753512-d45c-484a-b059-5a88a0d8c207 | 72 |
| Northern Ireland | 919573 / 4aff4073-b646-4a29-86ed-61d699e4e4ec | 17 | 919580 / e0482a2c-76f0-40a5-8ce8-a4648d50e7d5 | 18 |
| Total | | 650 | | 659 |

- Terms, on every map page: "The information contained within this website created by
  parlconst.org is licensed under CC BY 4.0". Also: "If you do reuse this data please
  ensure that you credit parlconst.org as the source."
- It credits Ordnance Survey and Ordnance Survey of Northern Ireland data as its base,
  so credit those too.
- An amateur reconstruction ("it is almost inevitable that there may be some errors").

### Boundary Commission for Scotland

- Page: https://www.bcomm-scotland.independent.gov.uk/boundary-maps/boundary-maps-data-files/
- Shapefiles, British National Grid: 3rd review 1983 (72 seats), 4th review 1995 (72),
  5th review 2005 (59).
- Terms (PDF linked from that page): "We grant you a non-exclusive, royalty-free,
  perpetual licence to use IPR in Historical Electoral Data." Required credit:
  "© Boundary Commission for Scotland, Local Government Boundary Commission for
  Scotland. Contains Ordnance Survey data © Crown copyright and database rights 2013".
- The terms say "use" and never say "publish" or "share". The required credit line
  implies display to others is expected, but that is a reading, not a quote.
- Needed only for 1983 Scotland. ONS covers Scotland in 1997, 2001 and 2005. The
  parlconst 1983 Scottish map is largely based on these files, so using it instead does
  not avoid these terms.

## How good the shapes are

- **parlconst 1997 against ONS 2001** (both simplified to 25 m): all 641 seats matched one
  to one; 548 overlap by more than 99%, 624 by more than 95%. The largest gaps are
  coastal, from sea or estuary being included on one side.
- **parlconst 1983 Scotland against the Commission's file:** all 72 seats matched, and
  each lies at least 99% within its counterpart.
- No official file was found to check 1983 England, Wales or Northern Ireland against. The
  1997 result is indirect evidence for the same author's method.
- parlconst shapes: no two seats overlap by more than about 0.05 km². Some outlines are
  invalid and need repair (14 in 1983, 39 in 1997). Names are abbreviated, with a few
  typos, and one 1997 seat near Southend has no name.
- Sea is included in many coastal seats (Orkney and Shetland is 32,000 km² against 2,700).
  1983 England and Wales need clipping to a coastline; the ONS outline would serve.

## 1992: three seats differ from 1987, not one

The 1990 Order (https://www.legislation.gov.uk/uksi/1990/1307/schedule/made) replaced
Milton Keynes *and Buckingham* with three seats: three wards moved from Buckingham to
Milton Keynes South West.

- Its ward lists for North East Milton Keynes and Milton Keynes South West are the same as
  in the 1995 Order used for 1997, so the 1997 shapes can be reused for 1992.
- 1992 Buckingham is the 1983 shape less the part now in Milton Keynes South West (about
  16 km²).
- The outlines agree to within about 2 km² of slivers, to be tidied.

## Interim changes between 1983 and 1992

- Crawley and Horsham: settled. The 1987 Order (S.I. 1987/462) came into force on
  1 April 1987, before the June election, so the parlconst map is right for 1987.
- Later Orders exist: S.I. 1987/937, 2208 and 2209 (England), 1987/2050 (Wales), 1987/469
  and 1990/2298 (Scotland). Their contents were not checked. parlconst calls most interim
  changes "minor in nature" and flags only Crawley/Horsham and Milton Keynes as substantial.

## Trial maps at the stored maps' size (2026-12-28)

Phil: "look at current stored maps - we want to be in the same ballpark in terms of file
sizes for each".

| Map | Size | Points | Seats |
|-|-|-|-|
| Stored map-1 (2010 seats) | 172 KB | 8,084 | 650 |
| Stored map-2 (2024 seats) | 210 KB | 11,831 | 650 |
| Trial 1997 | 168 to 190 KB | 10,822 to 13,539 | 659 |
| Trial 1983, clipped to land | 160 to 190 KB | 10,147 to 13,854 | 650 |

Made with mapshaper, 10,000-step quantization, seats kept when simplified. All seats
survive. The trials have not been looked at as pictures; there is no browser here.
