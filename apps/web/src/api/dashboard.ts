import { getProfile, listJobs, startSearch, updateProfile, uploadResume } from "./generated/sdk.gen";
import type { JobResponse, ProfileResponse, ProfileUpdate, SearchRequest, SearchResponse } from "./generated/types.gen";
import { unwrap } from "./unwrap";

export const fetchProfile = (): Promise<ProfileResponse> => unwrap(getProfile({ throwOnError: true }));

export const fetchJobs = (): Promise<JobResponse[]> => unwrap(listJobs({ throwOnError: true }));

export const saveProfile = (body: ProfileUpdate): Promise<ProfileResponse> =>
  unwrap(updateProfile({ body, throwOnError: true }));

export const sendResume = (file: File): Promise<ProfileResponse> =>
  unwrap(uploadResume({ body: { file }, throwOnError: true }));

export const runSearch = (body: SearchRequest): Promise<SearchResponse> =>
  unwrap(startSearch({ body, throwOnError: true }));
