# Learned routing rules: Rabobank service desk (BPI Challenge 2014)

The 25 rules covering the most tickets. Learned from the earlier 80% of incidents; each rule shows how many training tickets it covers and how often the service desk did what it says.

| First team | When | Tickets | Agree | Confidence |
|---|---|---|---|---|
| OTHER | ci name is not one of DCE000077, SBA000010, SBA000029, SBA000101, SBA000393, SBA000423 (+6 more) and ci subtype is not one of Desktop Application, SAP, no subtype and ci type is not one of computer, database, networkcomponents and km is not KM0001141 and service is other | 3832 | 2666 | 0.68 |
| TEAM0031 | ci name is SUB000456 and km is other and priority <= 4 and service is WBS000073 and urgency > 3 | 1264 | 397 | 0.29 |
| TEAM0075 | ci name is not one of DTA000056, SUB000113 and ci subtype is not one of SAP, Server Based Application, Web Based Application and ci type is not computer and km is other and service is not one of WBS000072, WBS000073, WBS000089, WBS000094, WBS000096, WBS000110 (+7 more) | 1120 | 379 | 0.31 |
| TEAM0031 | ci name is not one of CBA000014, SBA000451, SBA000458, SBA000459, SBA000464, SUB000455 (+2 more) and ci subtype is Server Based Application and km is other and priority <= 4 and service is WBS000073 | 1048 | 327 | 0.28 |
| TEAM0008 | ci name is not one of SBA000142, SUB000113 and ci subtype is Server Based Application and ci type is application and impact <= 4 and km is not one of KM0000480, KM0000611, KM0000656, KM0001350 and service is not one of WBS000016, WBS000043, WBS000072, WBS000073, WBS000094, WBS000128 (+7 more) | 1041 | 471 | 0.42 |
| TEAM0016 | ci subtype is not SAP and ci type is not computer and km is KM0001106 and service is WBS000263 and urgency <= 4 | 760 | 433 | 0.53 |
| TEAM0018 | km is other and priority > 4 and service is WBS000072 | 741 | 358 | 0.45 |
| TEAM0039 | ci name is not SUB000455 and km is KM0002043 and priority <= 4 and service is WBS000073 | 634 | 258 | 0.37 |
| TEAM0023 | ci name is WBA000133 and ci subtype is not Server Based Application and impact > 3 and km is other and priority <= 4 and service is WBS000073 | 511 | 121 | 0.20 |
| OTHER | ci subtype is not SAP and ci type is not computer and km is KM0000656 and service is not one of WBS000072, WBS000073, WBS000152, WBS000223, WBS000263, other | 472 | 471 | 0.99 |
| TEAM0049 | ci name is SUB000113 and ci subtype is not SAP and ci type is not computer and km is not one of KM0000225, KM0000480, KM0000611, KM0000656, other and service is not one of WBS000072, WBS000073, WBS000094, WBS000128, WBS000152, WBS000223 (+3 more) | 466 | 170 | 0.32 |
| TEAM0018 | km is KM0001113 and priority > 4 and service is WBS000072 | 439 | 230 | 0.48 |
| TEAM0023 | ci name is WBA000058 and ci subtype is not Server Based Application and ci type is application and km is other and priority <= 4 and service is WBS000073 | 435 | 102 | 0.20 |
| TEAM0086 | ci name is other and ci subtype is not Desktop and ci type is computer and km is KM0001444 and priority > 4 and service is not one of WBS000072, WBS000073 | 428 | 212 | 0.45 |
| TEAM0044 | ci name is not SUB000113 and ci subtype is Server Based Application and ci type is not computer and km is not one of KM0000480, KM0000611, KM0000656 and service is WBS000219 | 413 | 178 | 0.38 |
| TEAM0044 | ci name is DTA000057 and ci subtype is not SAP and ci type is not computer and impact > 3 and km is not one of KM0000480, KM0000611, KM0000656, KM0001655 and service is WBS000094 | 413 | 153 | 0.33 |
| TEAM0069 | ci name is not one of SBA000074, SBA000076 and ci subtype is not SAP and ci type is not computer and km is not other and service is WBS000152 | 398 | 224 | 0.51 |
| TEAM0018 | km is KM0001114 and service is WBS000072 | 383 | 298 | 0.73 |
| TEAM0008 | ci name is not SUB000113 and ci subtype is Server Based Application and ci type is not computer and km is not one of KM0000480, KM0000611, KM0000656 and service is WBS000016 | 373 | 266 | 0.67 |
| OTHER | ci name is not SBA000607 and ci subtype is not SAP and ci type is not computer and km is KM0001825 and service is WBS000263 | 354 | 228 | 0.59 |
| TEAM0105 | ci subtype is not SAP and ci type is not computer and km is KM0000480 and service is not one of WBS000072, WBS000073, WBS000152, WBS000263, other | 347 | 317 | 0.88 |
| TEAM0003 | ci subtype is not SAP and ci type is not computer and impact > 2 and km is KM0000611 and service is not one of WBS000072, WBS000073, WBS000152, WBS000223, WBS000263, WBS000296 (+1 more) and urgency > 3 | 346 | 258 | 0.70 |
| TEAM0069 | ci name is not one of SBA000074, SBA000076 and ci subtype is not SAP and ci type is not computer and km is other and service is WBS000152 | 336 | 195 | 0.53 |
| TEAM0023 | ci name is SUB000456 and km is KM0000741 and priority <= 4 and service is WBS000073 | 336 | 91 | 0.23 |
| TEAM0031 | ci name is SUB000456 and km is KM0001736 and priority <= 4 and service is WBS000073 | 327 | 121 | 0.32 |

# Learned handling steps

## incident
- **reassign** when *(ci name is not SUB000456 and km is KM0001444) OR service is WBS000088 or WBS000263* (confidence 0.65; e.g. IM0000004, IM0000005, IM0000011)
- **contact customer** when *(ci name is DTA000019 and km is other and service is not WBS000073) OR (ci name is SBA000088 and service is not WBS000073) OR (ci name is SBA000317 and impact <= 4 and service is not WBS000073 and urgency <= 3) OR (ci name is SBA000317 and impact > 4 and service is not WBS000073)* (confidence 0.81; e.g. IM0000028, IM0000038, IM0000042)
- **involve vendor** when *(ci name is not one of DTA000031, SAN000182 and ci type is not computer and km is KM0000316 and service is not WBS000016) OR (ci type is not computer and service is WBS000016) OR (ci name is not other and ci type is computer and km is KM0001447 and urgency > 4) OR (ci name is other and ci type is computer and km is not one of KM0000274, KM0000315 and urgency > 4) OR (ci name is DTA000031 or SAN000182 and ci type is not computer and service is not WBS000016) OR (ci subtype is Banking Device and ci type is computer and km is not KM0000274 and urgency <= 4) OR (ci type is computer and km is KM0000274)* (confidence 0.90; e.g. IM0000028, IM0000035, IM0000038)
- **reopen** when *never* (confidence 0.95; e.g. IM0000021, IM0000034, IM0000059)
- **change priority** when *(ci name is not SBA000782 and impact > 4 and km is KM0001106) OR (ci name is SBA000782 and impact > 4)* (confidence 0.97; e.g. IM0000064, IM0000067, IM0000074)

## request for information
- **reassign** when *(ci subtype is not Web Based Application and ci type is not application and km is not KM0000226 and service is not WBS000228 and urgency <= 4) OR (ci name is other and ci subtype is Web Based Application and ci type is not application and km is not KM0000226 and service is not WBS000228) OR (ci subtype is not Web Based Application and ci type is application and service is not one of WBS000094, WBS000219, WBS000228) OR (ci subtype is Web Based Application and ci type is application and km is not other and service is not one of WBS000219, WBS000228)* (confidence 0.63; e.g. IM0000049, IM0000053, IM0000061)
- **involve vendor** when *never* (confidence 0.95; e.g. IM0000048, IM0000049, IM0000092)
- **contact customer** when *never* (confidence 0.93; e.g. IM0000073, IM0000088, IM0000129)
- **reopen** when *never* (confidence 0.91; e.g. IM0000048, IM0000053, IM0000061)
- **change priority** when *km is KM0001106* (confidence 0.97; e.g. IM0000129, IM0000160, IM0000276)
