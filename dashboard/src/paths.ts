// The dashboard's pages, each path written once.
export const QUEUE_PAGE = "/";
export const INSTRUCTIONS_PAGE = "/instructions";

export function claimPage(claimId: string): string {
  return `/claims/${claimId}`;
}

export const CLAIM_PAGE = claimPage(":claimId");
