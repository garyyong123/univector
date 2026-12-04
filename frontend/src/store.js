import { create } from 'zustand'

// Flow: locate -> confirm_location -> destination -> routing -> navigating -> arrived
export const FLOW = {
  LOCATE: 'locate',
  CONFIRM_LOCATION: 'confirm_location',
  DESTINATION: 'destination',
  ROUTING: 'routing',
  NAVIGATING: 'navigating',
  ARRIVED: 'arrived',
}

// ?campus=<id> in the page URL picks the campus pack; null = use the one /api/campuses marks "default": true.
const initialCampusId = new URLSearchParams(window.location.search).get('campus')

export const useStore = create((set) => ({
  // Campus pack
  campuses: [], // GET /api/campuses
  setCampuses: (campuses) => set({ campuses }),
  campusId: initialCampusId,
  setCampusId: (campusId) => {
    const url = new URL(window.location.href)
    url.searchParams.set('campus', campusId)
    window.history.replaceState(null, '', url)
    set({ campusId, campus: null, campusError: null })
  },
  campus: null, // GET /api/campus: campus.json + branding
  campusError: null,
  setCampus: (campus) => set({ campus, campusError: null }),
  setCampusError: (campusError) => set({ campusError }),

  // UI preferences
  lang: 'en', // 'zh' | 'en' | 'ms'
  setLang: (lang) => set({ lang }),
  accessible: false,
  setAccessible: (accessible) => set({ accessible }),

  // Flow state
  flow: FLOW.LOCATE,
  setFlow: (flow) => set({ flow }),
  locateCandidates: [],
  setLocateCandidates: (locateCandidates) => set({ locateCandidates }),
  currentNode: null, // confirmed node_id
  setCurrentNode: (currentNode) => set({ currentNode }),
  destination: null, // /api/destination response
  setDestination: (destination) => set({ destination }),
  route: null, // /api/route response
  setRoute: (route) => set({ route, currentStep: 0 }),
  currentStep: 0,
  setCurrentStep: (currentStep) => set({ currentStep }),

  // 3D view
  focusedBuilding: null, // building id or null for campus overview
  setFocusedBuilding: (focusedBuilding) => set({ focusedBuilding }),

  reset: () =>
    set({ flow: FLOW.LOCATE, locateCandidates: [], currentNode: null, destination: null, route: null, currentStep: 0 }),
}))
