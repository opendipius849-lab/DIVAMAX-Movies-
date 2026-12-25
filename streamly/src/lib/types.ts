export type Movie = {
  slug: string;
  title: string;
  year: number;
  director: string;
  cast: string;
  genres: string[];
  runtime: number;
  rating: number;
  collection: string;
  blurb: string;
  source: string;
  identifier: string;
  file: string;
  streamUrl: string;
  license: string;
  sourcePage: string;
  poster: string;
  sizeMb: number;
};

export type Channel = {
  id: string;
  number: number;
  name: string;
  country: string;
  countryName: string;
  flag: string;
  categories: string[];
  languages: string[];
  network: string | null;
  isNsfw: boolean;
  streamCount: number;
  bestQuality: string;
  online: boolean;
  browserPlayable: boolean;
  hasGuide: boolean;
};

export type ChannelStream = {
  index: number;
  url: string;
  title: string;
  quality: string;
  labels: string[];
  feed: string;
  online: boolean;
  relayOnly: boolean;
  browserPlayable: boolean;
};

export type ChannelDetail = {
  id: string;
  name: string;
  network: string | null;
  owners: string[];
  country: string;
  countryName: string;
  flag: string;
  categories: { id: string; name: string }[];
  languages: { code: string; name: string }[];
  website: string | null;
  logo: string | null;
  number: number;
  streams: ChannelStream[];
  online: boolean;
};

export type Facet = { id: string; name: string; count: number };

export type ChannelListResponse = {
  total: number;
  page: number;
  limit: number;
  items: Channel[];
};

export type Meta = {
  channels: number;
  streams: number;
  channelsWithStreams: number;
  online?: number;
  version?: string;
};
