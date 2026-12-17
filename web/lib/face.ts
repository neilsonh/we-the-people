import { federalPhotos, partyCode, type Party } from "./people";

export type Face = { personId: string; name: string; party: Party; photos: string[]; state: string; chamber: string };

export type FaceRow = {
  personId: string;
  name: string;
  party: string | null;
  photo: string | null;
  official: string | null;
  state: string;
  chamber: string;
};

export const FACE = `
  i.person_id as "personId", coalesce(m.full_name, m.first_name || ' ' || m.last_name) as name, m.party,
  m.photo_url as photo, m.official_photo_url as official, m.state, m.chamber`;

export const FACE_ID = `person_ids i on i.scheme = 'bioguide' and i.value = m.bioguide_id`;

export function face(row: FaceRow): Face {
  return {
    personId: row.personId,
    name: row.name,
    party: partyCode("federal", row.party),
    photos: federalPhotos(row.photo, row.official),
    state: row.state,
    chamber: row.chamber,
  };
}
