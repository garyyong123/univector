# Campus3D – User-Side System Design & UX Blueprint

> **Source note.** Teammate's UX proposal, saved as received. The pasted version had lost its reference
> images and its rendered diagrams (only the node labels survived), so the Mermaid diagrams below were
> rebuilt from those labels. "Campus3D" is the working name used in the proposal; the project is UniVector.
> Section 11 assumes React; UniVector's agreed stack is plain JavaScript + Vite (see `CLAUDE.md`), so read
> that section as a structure suggestion, not a file list. Indoor / multi-floor and accessible routes,
> listed as Phase 3 below, are already part of UniVector's data model and API.

Since campus map generation is an admin-side function, I recommend separating Campus3D into two independent experiences:

1. **User Side – Campus Discovery & 3D Navigation:** Students, visitors, parents and university staff can discover campuses, explore buildings, search for facilities and navigate around the campus.
2. **Admin Side – Campus Management & 3D Map Generation:** Administrators create campus maps, configure 3D buildings, define pathways, manage locations and publish maps.

For now, we will focus entirely on the User Side (User Journey A).

The user-side experience should be similar to Google Maps, but with an important difference: instead of navigating ordinary streets, users navigate a university campus through an interactive 3D environment.

My recommendation is to make the 3D map the central feature of the entire application. All other modules should support the user's ability to discover, understand and navigate the campus.

## 1. Product concept and user experience

**Campus3D** — *Explore. Discover. Navigate.*

### Core product concept

An interactive 3D campus navigation platform that allows users to explore university campuses, discover facilities and receive visual navigation guidance to their desired destinations.

### Primary user capabilities
- Browse and select university campuses.
- Explore campus environments in 3D.
- Search for buildings and facilities.
- View building details and information.
- Navigate between two campus locations.
- Discover nearby facilities.
- Customize the map viewing experience.
- Save favourite locations.
- Share campus locations with others.

### 1.1 Target users

| User type | Main needs |
|---|---|
| University students | Find lecture halls, classrooms, laboratories and facilities |
| New students | Familiarize themselves with unfamiliar campus environments |
| Visitors | Find buildings, offices and university facilities |
| Parents | Locate administrative offices and visitor destinations |
| University staff | Find other departments, buildings and facilities |

### 1.2 Main UX principles

I recommend following these five principles:

1. **Map-first experience:** The 3D map should always be the main focus during navigation.
2. **Search-first discovery:** Users should be able to find any building or facility quickly.
3. **Minimal navigation steps:** Getting directions should require as few interactions as possible.
4. **Visual navigation:** Users should understand where to walk through a highlighted 3D route.
5. **Consistent interface:** Campus switching, searching and navigation should work consistently across all campuses.

## 2. Detailed user-side modules

I recommend dividing the user side into 8 main modules, with supporting submodules.

**User-side module architecture — Campus3D User Platform**

| # | Module | Summary |
|---|---|---|
| 01 | Campus Discovery | Browse universities |
| 02 | Campus Overview | Campus information |
| 03 | 3D Map Exploration | Interactive map |
| 04 | Search & Discovery | Find locations |
| 05 | Navigation | Route guidance |
| 06 | Location Details | Building information |
| 07 | Personalization | Saved locations |
| 08 | User Settings | Preferences |

### Module 01 – Campus Discovery

**Purpose:** Allow users to discover and select available university campuses. This is the entry point of the user application.

| Submodule | Functionality |
|---|---|
| Campus Listing | Display all available university campuses |
| Campus Search | Search by university or campus name |
| Campus Filtering | Filter by country, state or university |
| Featured Campuses | Display popular or recommended campuses |
| Campus Preview | Display a campus thumbnail and basic information |
| Campus Selection | Allow users to enter a selected campus |

Suggested UI elements:
- Search bar.
- Featured campus cards.
- Campus thumbnail images.
- University name and campus location.
- Campus category or tags.
- Explore Campus button.
- Recently explored campuses.

**Example user interaction:** A user opens Campus3D, searches for Xiamen University Malaysia and selects its Sepang campus. The system loads the selected campus overview.

### Module 02 – Campus Overview

**Purpose:** Provide an introduction to the selected campus before users enter the 3D map.

| Submodule | Functionality |
|---|---|
| Campus Information | Display university and campus information |
| Campus Preview | Display a visual campus preview |
| Campus Statistics | Display number of buildings and facilities, if available |
| Campus Highlights | Showcase important campus locations |
| Popular Destinations | Show frequently visited buildings |
| Enter Campus | Open the interactive 3D map |

Suggested content:
- University name.
- Campus name.
- Campus location.
- Campus description.
- Campus image.
- Important facilities.
- Popular destinations.
- Explore 3D Campus button.

I recommend keeping this page relatively simple. Users should not have to read too much before accessing the map.

### Module 03 – 3D Map Exploration *(core feature)*

**Purpose:** Allow users to freely explore the university campus through an interactive 3D environment.

| Submodule | Functionality |
|---|---|
| 3D Map Rendering | Render campus buildings, roads and surroundings |
| Camera Controls | Rotate, zoom, pan and tilt |
| Building Interaction | Click buildings to view information |
| Location Markers | Display important campus locations |
| Map Layers | Toggle buildings, roads, trees and facilities |
| 2D / 3D View | Switch between overhead 2D and 3D |
| Current Location | Show user's location when supported |
| Map Re-centering | Return camera to campus default position |
| Full-screen Mode | Expand the map to full screen |
| Map Legend | Explain symbols and map markers |

**Important design decision:** I recommend having two modes within this module:
- **Explore Mode:** Users freely rotate and explore the 3D campus without navigation instructions.
- **Navigation Mode:** The system highlights a route and displays step-by-step directions.

This avoids overcrowding the interface.

### Module 04 – Search & Location Discovery

**Purpose:** Allow users to search for buildings, departments and facilities.

| Submodule | Functionality |
|---|---|
| Global Location Search | Search for any campus location |
| Search Suggestions | Display matching results while typing |
| Category Search | Search by facility category |
| Recent Searches | Display previous search queries |
| Popular Locations | Recommend commonly searched locations |
| Nearby Places | Find facilities near a selected location |
| Search Result Highlighting | Highlight selected location on 3D map |

Suggested searchable categories:

| Category | Examples |
|---|---|
| Academic | Lecture halls, classrooms, laboratories |
| Administration | Registrar, finance office, admissions |
| Accommodation | Hostels, residential colleges |
| Food & Beverage | Cafeterias, restaurants, convenience stores |
| Facilities | Library, gymnasium, auditorium |
| Transportation | Parking, bus stops, drop-off points |
| Other | Toilets, prayer rooms, student lounges |

Search results should display the building name, category and a short description.

### Module 05 – Navigation & Directions *(core feature)*

**Purpose:** Provide users with directions between two campus locations.

| Submodule | Functionality |
|---|---|
| Starting Point | Select current location or another building |
| Destination Selection | Choose destination from search results |
| Route Calculation | Calculate available walking routes |
| Route Visualization | Display highlighted path on 3D map |
| Route Information | Display estimated distance and walking time |
| Turn-by-turn Guidance | Display individual navigation instructions |
| Route Alternatives | Offer alternative routes when available |
| Route Recalculation | Recalculate when user changes destination or route |
| Navigation Controls | Start, pause, exit or restart navigation |
| Destination Arrival | Display arrival confirmation |

**Example navigation:** Starting point: Main Entrance. Destination: University Library.

The system should display:
- Estimated walking time.
- Walking distance.
- Highlighted path.
- Direction arrows.
- Step-by-step instructions.
- Destination marker.

One important distinction: if your system does not have live positioning, it should provide simulated or manually selected starting locations rather than claiming to offer real-time GPS navigation.

### Module 06 – Building & Location Details

**Purpose:** Provide additional information when users click a building or location on the 3D map.

| Submodule | Functionality |
|---|---|
| Building Information | Display building name and description |
| Building Category | Identify building type |
| Department Information | Display departments located inside |
| Facilities Information | Display available facilities |
| Opening Hours | Show operating hours when available |
| Contact Information | Display phone number, email or website |
| Location Preview | Highlight the selected building |
| Navigate Here | Set the building as destination |
| Save Location | Add location to favourites |
| Share Location | Share location with another user |

**Interaction example.** When a user clicks the Library building:
1. The selected building gets highlighted.
2. An information panel appears.
3. The panel displays the library name and description.
4. User can click "Navigate Here".
5. The destination is automatically filled into the navigation module.

### Module 07 – Personalization & Saved Locations

**Purpose:** Allow users to personalize their campus exploration experience.

| Submodule | Functionality |
|---|---|
| Favourite Locations | Save frequently visited buildings |
| Recent Locations | Track previously explored places |
| Recent Campuses | Remember previously visited campuses |
| Personal Shortcuts | Quickly access favourite locations |
| Default Campus | Set a preferred campus |
| User Profile | Manage basic account information |

This module can be optional for the first MVP. Basic campus exploration should not require an account.

### Module 08 – User Settings & Preferences

**Purpose:** Allow users to configure the map and application experience.

| Submodule | Functionality |
|---|---|
| Map Appearance | Dark or light map theme |
| Map Display | Show or hide buildings and labels |
| Camera Preferences | Configure default camera perspective |
| Navigation Preferences | Configure route display preferences |
| Language | Select application language |
| Accessibility | Configure text size and visual contrast |
| Location Permission | Enable or disable location access |
| Account Settings | Manage user account |

## 3. User-side system flowcharts

I recommend preparing four main flowcharts to describe the application logic. Each flowchart represents a different user activity.

### 3.1 Overall user journey flowchart

This describes how a user moves through the entire platform.

```mermaid
flowchart TD
    A[Open Campus3D] --> B[Landing Page]
    B --> C{Choose an action}
    C -->|Explore| D[Campus Discovery]
    D --> E[Search or Browse Campuses]
    E --> F[Select University Campus]
    F --> G[Campus Overview]
    G --> H[Enter 3D Campus]
    H --> I[Interactive 3D Map]
    I --> J{User action}
    J -->|Explore| K[Explore Buildings]
    J -->|Search| L[Search Locations]
    J -->|Navigate| M[Get Directions]
    J -->|Settings| N[Map Preferences]
    K --> O[View Location Details]
    L --> O
    M --> P[Navigation Mode]
    O --> P
    P --> Q[Follow Route]
    Q --> R[Destination Reached]
```

### 3.2 Campus discovery flowchart

This covers how users find and enter a university campus.

```mermaid
flowchart TD
    A[Open Platform] --> B[Landing Page]
    B --> C[Campus Discovery]
    C --> D[Enter Search Query]
    D --> E{Matching Campus Found?}
    E -->|Yes| F[Display Search Results]
    E -->|No| G[Display No Results]
    G --> H[Modify Search]
    H --> D
    F --> I[Select Campus]
    C --> J[Browse Featured Campuses]
    J --> I
    I --> K[Campus Overview]
    K --> L{Enter Campus?}
    L -->|Yes| M[Load 3D Map]
    M --> N[Start Exploring]
    L -->|No| C
```

### 3.3 Location search and navigation flowchart

This is arguably the most important functional flow in your application.

```mermaid
flowchart TD
    A[3D Campus Map] --> B[Open Search]
    B --> C[Enter Destination]
    C --> D[Display Search Suggestions]
    D --> E[Select Location]
    E --> F[Display Location Details]
    F --> G{Choose Action}
    G -->|View Location| H[Highlight Building]
    G -->|Navigate Here| I[Set Destination]
    I --> J{Starting Point}
    J -->|Current Location| K[Get User Location]
    J -->|Select Manually| L[Choose Starting Point]
    K --> M[Calculate Route]
    L --> M
    M --> N{Route Available?}
    N -->|No| O[Display No Route Message]
    N -->|Yes| P[Display Route Options]
    P --> Q[Select Route]
    Q --> R[Show Distance and ETA]
    R --> S[Start Navigation]
    S --> T[Display Step-by-Step Directions]
    T --> U{Destination Reached?}
    U -->|No| T
    U -->|Yes| V[Arrival Confirmation]
    V --> W[Return to Map]
```

### 3.4 Building interaction flowchart

This describes what happens when users interact directly with buildings in the 3D environment.

```mermaid
flowchart TD
    A[Interactive 3D Map] --> B[User Clicks Building]
    B --> C[Identify Selected Object]
    C --> D{Is Building Registered?}
    D -->|No| E[Display Basic Object Information]
    D -->|Yes| F[Retrieve Building Information]
    F --> G[Highlight Selected Building]
    G --> H[Open Information Panel]
    H --> I{User Action}
    I -->|Navigate| J[Set as Destination]
    J --> K[Navigation Setup]
    I -->|Save| L[Add to Favourites]
    I -->|Share| M[Generate Location Link]
    I -->|Close| N[Close Information Panel]
```

## 4. User journey map

A user journey map describes the user's experience, actions, thoughts and potential problems at each stage.

For your project, I recommend using a realistic scenario:

**Scenario:** A new student visits a university for the first time. They need to find the university library from the main entrance.

**User persona — New University Student** (first-time campus visitor)

**User goal:** Find the university library without getting lost.

User expectations:
- Easy-to-understand campus layout.
- Accurate building locations.
- Clear walking directions.
- Quick access to destination information.

### 4.1 Journey stages

1. **Stage 1 – Discover Campus** (Landing Page)
   - Action: Opens Campus3D and searches for the university.
   - Thought: "Does this platform have my university?"
   - Touchpoint: Search bar and campus cards.
   - Pain point: Too many campuses or difficult search.
   - Opportunity: Search suggestions and featured campuses.
2. **Stage 2 – Select Campus** (Campus Overview)
   - Action: Selects the university campus.
   - Thought: "Is this the correct campus?"
   - Touchpoint: Campus information and preview.
   - Pain point: Multiple campuses with similar names.
   - Opportunity: Display clear campus names, location and preview.
3. **Stage 3 – Explore 3D Map** (3D Map)
   - Action: Opens the interactive 3D map and explores buildings.
   - Thought: "Where is the library?"
   - Touchpoint: 3D map, search and location markers.
   - Pain point: Too many objects or unfamiliar building names.
   - Opportunity: Building labels, categories and search.
4. **Stage 4 – Search Destination** (Search Module)
   - Action: Searches for the university library.
   - Thought: "I found it. How do I get there?"
   - Touchpoint: Search results and building details.
   - Pain point: Search results may contain similar locations.
   - Opportunity: Show building category, name and description.
5. **Stage 5 – Navigate** (Navigation Module)
   - Action: Selects the starting point and requests directions.
   - Thought: "Which pathway should I follow?"
   - Touchpoint: Highlighted route and step-by-step instructions.
   - Pain point: Complex campus pathways.
   - Opportunity: Clear route highlighting and directional arrows.
6. **Stage 6 – Arrival** (Navigation Complete)
   - Action: Reaches the library.
   - Thought: "I have arrived at the correct building."
   - Touchpoint: Destination marker and arrival notification.
   - Pain point: Unclear building entrance.
   - Opportunity: Show building entrance and arrival confirmation.

### 4.2 Journey experience evaluation

This is a conceptual UX assessment, not measured user-testing data.

| Journey stage | Expected experience | Priority |
|---|---|---|
| Discover | Easy campus search | High |
| Select | Clear campus identification | High |
| Explore | Smooth 3D interaction | Very high |
| Search | Relevant results | Very high |
| Navigate | Clear route instructions | Very high |
| Arrival | Confirm destination | High |

The biggest UX risk is not the campus selection page. It is whether users can understand the 3D map and follow the route without confusion.

## 5. User-side sitemap

The sitemap describes the overall page hierarchy and navigation structure.

I recommend keeping the public pages accessible without login, while requiring an account only for optional personalized functions.

```mermaid
flowchart LR
    root[Campus3D Website] --> home[Home / Landing Page]
    root --> explore[Explore Campuses]
    root --> account[User Account]
    root --> help[Help and Information]

    home --> h1[Featured Campuses]
    home --> h2[Search Campuses]
    home --> h3[Recently Explored]

    explore --> csr[Campus Search Results]
    csr --> co[Campus Overview]
    co --> map[3D Campus Map]

    map --> mx[Map Exploration]
    map --> sd[Search and Discovery]
    map --> nav[Navigation]
    map --> ld[Location Details]
    map --> ms[Map Settings]

    mx --> mx1[Building Interaction]
    mx --> mx2[Map Layers]
    mx --> mx3[Camera Controls]
    mx --> mx4[2D / 3D View]

    sd --> sd1[Search Results]
    sd --> sd2[Category Search]
    sd --> sd3[Nearby Places]
    sd --> sd4[Recent Searches]

    nav --> n1[Starting Point]
    nav --> n2[Destination]
    nav --> n3[Route Options]
    nav --> n4[Turn-by-turn Guidance]
    nav --> n5[Arrival Confirmation]

    ld --> l1[Building Information]
    ld --> l2[Department Information]
    ld --> l3[Facilities]
    ld --> l4[Opening Hours]

    ms --> s1[Map Appearance]
    ms --> s2[Map Layers]
    ms --> s3[Camera Preferences]

    account --> a1[Login]
    account --> a2[Register]
    account --> a3[Profile]
    account --> a4[Favourite Locations]
    account --> a5[Recent Activity]
    account --> a6[Account Settings]

    help --> x1[About]
    help --> x2[User Guide]
    help --> x3[FAQ]
    help --> x4[Contact]
```

### 5.1 Recommended navigation structure

Not every sitemap item needs its own full page. I recommend using a combination of full pages, side panels, modals and dropdowns.

| Page / Interface | UI type | Purpose |
|---|---|---|
| Home | Full page | Campus discovery |
| Search results | Full page or section | Campus search |
| Campus overview | Full page | Campus introduction |
| 3D campus map | Full-screen application | Main navigation |
| Search results | Dropdown / side panel | Location search |
| Building details | Side panel | Location information |
| Route guidance | Left sidebar | Navigation |
| Map settings | Right sidebar | Map configuration |
| Login / Register | Modal or page | User authentication |
| Favourites | Full page or account panel | Saved places |
| Help / FAQ | Full page | User support |

## 6. Main application UI architecture

This is the part I would spend the most time designing because it represents the primary user experience.

### 6.1 Recommended 3D navigation interface

I recommend a three-panel layout, with the map taking the largest area.

```text
+----------------------------------------------------------------------------------+
| Campus3D – Navigation Workspace                                                  |
+------------------------+------------------------------------+--------------------+
| Navigation             |                                    | Map Settings       |
|                        |                                    |                    |
| Starting point         |          Interactive 3D Map        | Map Layers         |
|   Main Entrance        |                                    |  [x] Buildings     |
| Destination            |   Campus buildings, roads,         |  [x] Roads         |
|   University Library   |   pathways and navigation route    |  [x] Facilities    |
|                        |                                    |  [x] Labels        |
| [ Get Directions ]     |       Zoom · Rotate · Pan          |  [x] Trees         |
|                        |                                    |                    |
| Route                  |                                    | Map View           |
| Walking · 5 min · 350 m|                                    |  3D View           |
| 1. Walk towards the    |                                    |  Camera Controls   |
|    main road           |                                    |                    |
| 2. Turn right at the   |                                    |                    |
|    junction            |                                    |                    |
| 3. Continue to the     |                                    |                    |
|    library             |                                    |                    |
+------------------------+------------------------------------+--------------------+
```

*Conceptual wireframe – the actual center panel should render the Three.js campus scene.*

### 6.2 Three-panel functionality

| Panel | Main functions | Behavior |
|---|---|---|
| Left sidebar | Search, directions, route details | Changes depending on selected activity |
| Center viewport | Interactive 3D campus | Always remains visible |
| Right sidebar | Map layers, camera and settings | Collapsible |

**Left sidebar – Dynamic interface.** Instead of showing every feature simultaneously, use different states:
- **Default:** Campus search and popular destinations.
- **Search:** Search input and matching results.
- **Location selected:** Building details.
- **Navigation setup:** Starting point and destination.
- **Navigation active:** Turn-by-turn instructions.
- **Navigation completed:** Arrival confirmation.

**Center viewport – Persistent map.** The 3D viewport should remain active when users open search results, building information or navigation instructions.

**Right sidebar – Map controls.** Keep the controls organized into collapsible categories:
- Map layers.
- Display options.
- Camera controls.
- Map appearance.
- Location settings.

## 7. Detailed page and screen inventory

This is the actual list of screens I recommend designing for the user-side prototype.

| ID | Screen | Key contents | Priority |
|---|---|---|---|
| U01 | Landing Page | Hero, search, featured campuses | High |
| U02 | Campus Search | Search results and filters | High |
| U03 | Campus Overview | Information and campus preview | Medium |
| U04 | 3D Map – Explore | Main interactive map | Critical |
| U05 | 3D Map – Search | Search suggestions and results | Critical |
| U06 | 3D Map – Location Details | Building information | High |
| U07 | 3D Map – Navigation Setup | Start and destination inputs | Critical |
| U08 | 3D Map – Active Navigation | Route and instructions | Critical |
| U09 | 3D Map – Settings | Layers and camera settings | High |
| U10 | Login | Authentication | Low |
| U11 | Register | Account creation | Low |
| U12 | Favourites | Saved campus locations | Low |
| U13 | Profile | User account settings | Low |
| U14 | Help Center | FAQ and instructions | Low |
| U15 | No Results / Error | Search and map error states | High |
| U16 | Navigation Complete | Arrival confirmation | High |

Notice that U04–U09 are technically different screen states within the same 3D navigation workspace. You do not necessarily need six separate web pages.

## 8. Functional requirements

These are the core functions that the user-side system should support.

| ID | Functional requirement | Description |
|---|---|---|
| FR01 | Browse campuses | Users can browse available campuses |
| FR02 | Search campuses | Users can search by university or campus name |
| FR03 | View campus details | Users can view campus information |
| FR04 | Load 3D map | Users can open a selected campus in 3D |
| FR05 | Control 3D map | Users can zoom, rotate, pan and tilt |
| FR06 | Select buildings | Users can click buildings to view details |
| FR07 | Search locations | Users can search buildings and facilities |
| FR08 | Filter locations | Users can filter locations by category |
| FR09 | Calculate routes | Users can request routes between two locations |
| FR10 | Display directions | Users can view step-by-step navigation |
| FR11 | View route information | Users can view estimated distance and duration |
| FR12 | Change map layers | Users can toggle map elements |
| FR13 | Change map perspective | Users can switch between 2D and 3D |
| FR14 | Save locations | Users can save favourite locations |
| FR15 | Share locations | Users can share a campus location |
| FR16 | Manage preferences | Users can customize map settings |

### 8.1 Non-functional requirements

| Category | Requirement |
|---|---|
| Performance | 3D map should load efficiently |
| Usability | Interface should be understandable for first-time users |
| Compatibility | Support modern desktop browsers |
| Responsiveness | Support tablet and mobile layouts |
| Reliability | Navigation should handle unavailable routes |
| Scalability | Support multiple universities and campuses |
| Maintainability | Use reusable frontend components |
| Accessibility | Provide readable labels and accessible controls |

## 9. Data structure required for the user side

Even though map generation is an admin-side feature, the user side still needs structured campus data.

I recommend the following database entities.

```mermaid
erDiagram
    UNIVERSITY ||--o{ CAMPUS : contains
    CAMPUS ||--o{ BUILDING : contains
    CAMPUS ||--o{ PATHWAY : contains
    CAMPUS ||--o{ FACILITY : contains
    BUILDING ||--o{ FACILITY : houses
    USER ||--o{ FAVOURITE : saves
    BUILDING ||--o{ FAVOURITE : referenced_by
    USER ||--o{ RECENT_ACTIVITY : creates
    CAMPUS ||--o{ RECENT_ACTIVITY : referenced_by
    BUILDING ||--o{ RECENT_ACTIVITY : referenced_by

    UNIVERSITY {
        int university_id PK
        string name
        string country
        string description
        string logo
    }
    CAMPUS {
        int campus_id PK
        int university_id FK
        string campus_name
        string location
        string description
        string model_reference
        string status
    }
    BUILDING {
        int building_id PK
        int campus_id FK
        string building_name
        string category
        float position_x
        float position_y
        float position_z
        string description
    }
    PATHWAY {
        int pathway_id PK
        int campus_id FK
        string pathway_type
        string coordinates
    }
    FACILITY {
        int facility_id PK
        int campus_id FK
        int building_id FK
        string facility_name
        string category
        string operating_hours
    }
    USER {
        int user_id PK
        string username
        string email
    }
    FAVOURITE {
        int favourite_id PK
        int user_id FK
        int building_id FK
    }
    RECENT_ACTIVITY {
        int activity_id PK
        int user_id FK
        int campus_id FK
        int building_id FK
        datetime visited_at
    }
```

**Additional recommendation:** For navigation, you will also need a pathway graph containing connected nodes and edges. A 3D model alone is not enough to calculate walking routes.

For example:
- Node A: Main Entrance.
- Node B: Road Junction.
- Node C: Library Entrance.
- Edge A–B: Walking pathway.
- Edge B–C: Walking pathway.

Your route algorithm can then use Dijkstra's algorithm or A* to calculate a suitable path.

The 3D map renders the route visually, while the graph determines where users can walk.

## 10. MVP development priorities

For a hackathon or short development timeline, I would not implement all 16 screens and eight modules immediately. Focus on a working end-to-end experience.

### Recommended MVP scope

**Phase 1 – Essential features (must have)**

- [ ] Landing page and campus selection
- [ ] Campus overview
- [ ] Interactive 3D campus rendering
- [ ] Camera rotation, zoom and pan
- [ ] Building selection and highlighting
- [ ] Location search
- [ ] Building information panel
- [ ] Starting point and destination selection
- [ ] Walking route calculation
- [ ] 3D route visualization
- [ ] Step-by-step directions

**Phase 2 – Enhanced features (should have)**
- 2D / 3D switching.
- Nearby facilities.
- Alternative walking routes.
- Map layers.
- Location sharing.
- Favourite locations.
- Recent searches.

**Phase 3 – Advanced features (future expansion)**
- GPS-based live positioning.
- Indoor navigation.
- Multi-floor building navigation.
- Accessibility-friendly routes.
- Real-time navigation recalculation.
- Personalized destination recommendations.

**My recommendation:** Your MVP should successfully demonstrate this complete scenario:

> Landing Page → Select University → Open 3D Campus → Search Library → Select Main Entrance as Starting Point → Generate Route → Follow Directions → Arrive at Library.

If this works smoothly, you already have a convincing core product.

## 11. Recommended frontend component architecture

Since your project uses React, Three.js and Python Flask, I would structure the user-side frontend around reusable components.

```text
frontend/
│
├── public/
│   ├── assets/
│   └── models/
│
├── src/
│   ├── components/
│   │   ├── common/
│   │   │   ├── Navbar.jsx
│   │   │   ├── SearchBar.jsx
│   │   │   ├── Modal.jsx
│   │   │   └── LoadingScreen.jsx
│   │   │
│   │   ├── campus/
│   │   │   ├── CampusCard.jsx
│   │   │   ├── CampusSearch.jsx
│   │   │   └── CampusOverview.jsx
│   │   │
│   │   └── map/
│   │       ├── CampusScene.jsx
│   │       ├── Building.jsx
│   │       ├── BuildingMarker.jsx
│   │       ├── MapControls.jsx
│   │       ├── MapLayers.jsx
│   │       ├── RouteRenderer.jsx
│   │       ├── LocationDetails.jsx
│   │       ├── SearchPanel.jsx
│   │       └── NavigationPanel.jsx
│   │
│   ├── pages/
│   │   ├── Home.jsx
│   │   ├── CampusSearch.jsx
│   │   ├── CampusOverview.jsx
│   │   ├── CampusMap.jsx
│   │   ├── Login.jsx
│   │   ├── Register.jsx
│   │   ├── Favourites.jsx
│   │   └── Profile.jsx
│   │
│   ├── services/
│   │   ├── campusService.js
│   │   ├── buildingService.js
│   │   ├── navigationService.js
│   │   └── userService.js
│   │
│   ├── hooks/
│   │   ├── useCampus.js
│   │   ├── useNavigation.js
│   │   └── useMapControls.js
│   │
│   ├── context/
│   │   ├── CampusContext.jsx
│   │   └── MapContext.jsx
│   │
│   ├── App.jsx
│   └── main.jsx
│
└── package.json
```

The most important architectural decision is to separate the 3D rendering logic from the navigation interface.

For example:
- `CampusScene.jsx`: Responsible for rendering the 3D campus.
- `Building.jsx`: Responsible for individual 3D buildings and interactions.
- `RouteRenderer.jsx`: Responsible for displaying calculated paths.
- `NavigationPanel.jsx`: Responsible for directions and route information.
- `MapControls.jsx`: Responsible for camera and map controls.

This separation will make it significantly easier to maintain and expand the project.

## 12. Final recommended development and UI design order

Do not generate every page randomly. Follow the actual user journey so the visual design remains consistent.

**UI design execution plan**

1. **Landing Page** — Establish the branding, campus discovery and search experience.
2. **Campus Overview** — Design how campus information is presented before entering the map.
3. **3D Campus Map – Default Explore Mode** — Design the main navigation workspace, including the 3D viewport and sidebars.
4. **3D Campus Map – Search Mode** — Design search suggestions, category filters and search results.
5. **3D Campus Map – Location Details** — Design the building information panel and location actions.
6. **3D Campus Map – Navigation Setup** — Design starting point, destination and route selection.
7. **3D Campus Map – Active Navigation** — Design highlighted routes, directional arrows and turn-by-turn instructions.
8. **Settings and Personalization** — Complete the map settings, favourites and account screens.

## 13. My final product recommendations

There are three decisions I strongly recommend making before moving into implementation.

**1. Use one persistent 3D navigation workspace.**
Don't create separate pages for searching, building details and navigation. They should be different states of the same map interface. This is much closer to Google Maps and avoids repeatedly reloading the 3D environment.

**2. Make building interaction a core feature, not just search.**
Users should be able to discover a building in two ways:
- Search for it using the search bar.
- Directly click the building in the 3D environment.

Both should open the same building information panel.

**3. Design navigation around actual campus pathways.**
This is the technical differentiator. A visually attractive 3D model is not automatically a navigation system. You need connected walking paths, building entrances, destination nodes and route calculation.

My proposed final product structure is:

**Campus3D — 3D University Campus Discovery & Navigation Platform**

| Part | Description |
|---|---|
| Campus Discovery | Find and select universities. |
| Campus Overview | Understand the campus. |
| Interactive 3D Campus Map | Explore buildings, discover facilities and interact with the campus environment. |
| Location Discovery | Search and explore places. |
| Smart Navigation | Calculate and follow routes. |

**Separate Admin Platform** *(out of current scope)*: Campus generation · 3D model management · Building configuration · Pathway management · Publishing.

The next best step is to design the actual UI screens, starting with the Landing Page and the main 3D Campus Navigation workspace. Those two interfaces will establish the visual identity and interaction patterns for almost the entire user-side system.
