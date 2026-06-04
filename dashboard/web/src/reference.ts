// Static reference lists used by the filter sidebar dropdowns.

export const RIJEKA_KVARTS = [
  "Centar",
  "Trsat",
  "Kantrida",
  "Zamet",
  "Pećine",
  "Krnjevo",
  "Sušak",
  "Donja Vežica",
  "Kozala",
  "Belveder",
  "Mlaka",
  "Banderovo",
  "Brajda",
  "Drenova",
  "Gornja Vežica",
  "Marčeljeva Draga",
  "Pehlin",
  "Podvežica",
  "Potok",
  "Rastočine",
  "Srdoči",
  "Škurinje",
  "Turnić",
  "Vojak",
];

export const PGZ_MUNICIPALITIES = [
  "Rijeka",
  "Opatija",
  "Kastav",
  "Kraljevica",
  "Bakar",
  "Crikvenica",
  "Novi Vinodolski",
  "Vrbovsko",
  "Delnice",
  "Mali Lošinj",
  "Cres",
  "Krk",
  "Rab",
  "Mrkopalj",
  "Skrad",
  "Ravna Gora",
  "Lokve",
  "Brod Moravice",
  "Fužine",
  "Čavle",
  "Kostrena",
  "Klana",
  "Jelenje",
  "Matulji",
  "Lovran",
  "Mošćenička Draga",
  "Viškovo",
  "Punat",
  "Vrbnik",
  "Omišalj",
  "Malinska-Dubašnica",
  "Dobrinj",
  "Baška",
  "Lopar",
  "Vinodolska općina",
];

export const PROPERTY_TYPES = [
  { value: "apartment", label: "Stan" },
  { value: "house", label: "Kuća" },
  { value: "studio", label: "Garsonijera" },
  { value: "land", label: "Zemljište" },
  { value: "commercial", label: "Poslovni prostor" },
  { value: "vacation_home", label: "Vikendica" },
] as const;

export const CONDITIONS = [
  { value: "new_build", label: "Novogradnja" },
  { value: "renovated", label: "Renovirano" },
  { value: "good", label: "Dobro" },
  { value: "needs_renovation", label: "Za adaptaciju" },
] as const;

export const ENERGY_CLASSES = ["A+", "A", "B", "C", "D", "E", "F", "G"] as const;

export const HEATINGS = [
  { value: "central", label: "Centralno" },
  { value: "gas", label: "Plinsko" },
  { value: "electric", label: "Električno" },
  { value: "etazno", label: "Etažno" },
  { value: "heat_pump", label: "Dizalica topline" },
  { value: "none", label: "Bez grijanja" },
] as const;

export const AMENITIES = [
  { value: "sea_view", label: "Pogled na more" },
  { value: "balcony", label: "Balkon" },
  { value: "terrace", label: "Terasa" },
  { value: "garden", label: "Vrt" },
  { value: "parking", label: "Parking" },
  { value: "garage", label: "Garaža" },
  { value: "elevator", label: "Lift" },
  { value: "ac", label: "Klima" },
  { value: "pool", label: "Bazen" },
] as const;

export const LISTED_BY = [
  { value: "private", label: "Privatno" },
  { value: "agency", label: "Agencija" },
] as const;

export const SOURCES = [
  { value: "njuskalo", label: "Njuskalo" },
  { value: "index_oglasi", label: "Index Oglasi" },
  { value: "nekretnine_hr", label: "Nekretnine.hr" },
  { value: "burza", label: "Burza Nekretnina" },
  { value: "burza_oglasi", label: "Burza Oglasi" },
  { value: "svehrnekretnine", label: "SveHrNekretnine" },
  { value: "plavi_oglasnik", label: "Plavi Oglasnik" },
  { value: "spatium", label: "Spatium" },
  { value: "dogma", label: "Dogma Nekretnine" },
  { value: "dux", label: "Dux Nekretnine" },
  { value: "kvadratko", label: "Kvadratko" },
] as const;
