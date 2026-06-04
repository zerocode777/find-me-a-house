// TypeScript types mirroring the FastAPI backend response shapes.

export type SourceSite =
  | "njuskalo"
  | "index_oglasi"
  | "crozilla"
  | "plavi_oglasnik"
  | "burza"
  | "burza_oglasi"
  | "nekretnine_hr"
  | "svehrnekretnine"
  | "spatium"
  | "dux"
  | "dogma"
  | "kvadratko";

export type PropertyType =
  | "apartment"
  | "house"
  | "studio"
  | "land"
  | "commercial"
  | "vacation_home";

export type Condition =
  | "new_build"
  | "renovated"
  | "good"
  | "needs_renovation"
  | "unknown";

export type EnergyClass = "A+" | "A" | "B" | "C" | "D" | "E" | "F" | "G" | "unknown";

export type Heating =
  | "central"
  | "gas"
  | "electric"
  | "etazno"
  | "heat_pump"
  | "none"
  | "unknown";

export type ListedBy = "private" | "agency" | "unknown";

export type Amenity =
  | "sea_view"
  | "balcony"
  | "terrace"
  | "garden"
  | "parking"
  | "garage"
  | "elevator"
  | "ac"
  | "pool";

export type ScrapeStatus = "running" | "success" | "partial" | "failed";

export interface ListingCard {
  id: string;
  title: string;
  source_url: string;
  price_eur: number;
  price_drop_eur: number | null;
  area_m2: number;
  rooms: number;
  property_type: PropertyType;
  municipality: string;
  neighborhood: string | null;
  latitude: number | null;
  longitude: number | null;
  first_seen_at: string | null;
  amenities: Amenity[];
  listed_by: ListedBy;
  agency_name: string | null;
  source_sites: SourceSite[];
  sources: SourceRef[];
  is_favorited: boolean;
  is_contacted: boolean;
  is_rejected: boolean;
  is_seen: boolean;
}

export interface ListingDetail extends ListingCard {
  description: string | null;
  lot_m2: number | null;
  bedrooms: number | null;
  year_built: number | null;
  condition: Condition;
  floor: number | null;
  total_floors: number | null;
  is_attic: boolean;
  energy_class: EnergyClass;
  heating: Heating;
  last_seen_at: string | null;
  status: string;
  notes: string | null;
  images: ImageRef[];
  price_history: PricePoint[];
}

export interface SourceRef {
  id: string;
  source_site: SourceSite;
  source_url: string;
  source_listing_id: string;
  first_seen_at: string | null;
}

export interface ImageRef {
  sequence: number;
  url: string;
}

export interface PricePoint {
  price_eur: number;
  observed_at: string;
}

export interface Filter {
  property_types?: PropertyType[];
  price_min?: number | null;
  price_max?: number | null;
  area_min?: number | null;
  area_max?: number | null;
  lot_min?: number | null;
  lot_max?: number | null;
  rooms_min?: number | null;
  rooms_max?: number | null;
  bedrooms_min?: number | null;
  bedrooms_max?: number | null;
  municipalities?: string[];
  neighborhoods?: string[];
  source_sites?: SourceSite[];
  year_built_min?: number | null;
  year_built_max?: number | null;
  conditions?: Condition[];
  floor_min?: number | null;
  floor_max?: number | null;
  energy_classes?: EnergyClass[];
  heatings?: Heating[];
  amenities_required?: Amenity[];
  amenities_mode?: "AND" | "OR";
  posted_within_days?: number | null;
  price_per_m2_min?: number | null;
  price_per_m2_max?: number | null;
  listed_by?: ListedBy[];
  exclude_keywords?: string[];
  include_rejected?: boolean;
  only_favorited?: boolean;
  only_unseen?: boolean;
}

export interface ListingsResponse {
  items: ListingCard[];
  total: number;
  limit: number;
  offset: number;
}

export interface Preset {
  id: string;
  name: string;
  filter_json: Filter;
  created_at: string;
}

export interface NeighborhoodStats {
  kvarts: { name: string; median_price_per_m2: number; count: number }[];
  municipalities: { name: string; median_price_per_m2: number; count: number }[];
}

export interface ScrapeRunInfo {
  source_site: SourceSite;
  started_at: string;
  completed_at: string | null;
  status: ScrapeStatus;
  listings_found: number;
  listings_new: number;
  error_message: string | null;
}

export interface ScrapeStatusResponse {
  by_source: { source_site: SourceSite; last_run: ScrapeRunInfo | null }[];
  running: ScrapeRunInfo[];
  recent: ScrapeRunInfo[];
}
