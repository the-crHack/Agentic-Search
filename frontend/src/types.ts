export interface EntityCell {
  value: string;
  source_url: string;
}

export interface Entity {
  attributes: Record<string, EntityCell>;
}

export interface TableResponse {
  query: string;
  columns: string[];
  entities: Entity[];
}
