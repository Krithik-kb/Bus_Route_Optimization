\# RouteWise – School Bus Route Optimization System



\## 1. Project Overview



\*\*RouteWise\*\* is a school bus route planning and optimization system designed to improve student transportation management through efficient bus allocation, pickup-stop management and route planning.



The system provides a centralized platform for school administrators to manage buses, students, pickup locations and transportation planning.



Its primary objective is to optimize school transportation by considering factors such as bus capacity, student pickup locations, geographical distance and, in future development stages, real-time traffic conditions and estimated travel time.



RouteWise aims to reduce unnecessary travel, improve fleet utilization, provide better visibility into bus assignments and support informed transportation decisions.



\## 2. Objectives



The main objectives of the project are:



\- Efficiently allocate students to available school buses.

\- Manage student information and pickup locations.

\- Maintain bus capacity constraints during allocation.

\- Generate baseline bus routes based on available geographical information.

\- Identify and report unassigned students or pickup groups.

\- Maintain planning snapshots for consistent route planning.

\- Compare different route plans and support planning decisions.

\- Introduce road-distance and traffic-aware route optimization.

\- Allow drivers to review and approve alternative routes.



\## 3. Technology Stack



| Component | Technology |

|---|---|

| Frontend | Next.js |

| Programming Language | TypeScript / JavaScript |

| Backend | Python, FastAPI |

| Database | Configured through backend database settings |

| API Communication | REST API |

| Backend Server | Uvicorn |

| Route Planning | Python-based baseline routing |

| Geographical Distance | Haversine Formula |

| Version Control | Git and GitHub |



\*\*Planned optimization technologies:\*\*

\- Google OR-Tools for Vehicle Routing Problem (VRP) optimization.

\- Road-routing services for actual road distances.

\- Traffic-aware mapping APIs for estimated travel times.



\## 4. System Architecture



RouteWise follows a frontend-backend architecture.



\### Frontend

The frontend provides the user interface through which administrators interact with the system.



Main modules include:

\- Dashboard

\- Bus Management

\- Student Management

\- Pickup Stops

\- Route Planner

\- Route Comparison

\- Approvals and Versions

\- Reports

\- Settings



\### Backend

The backend is developed using FastAPI and handles application logic, data management, API requests and route-planning operations.



Its responsibilities include:

\- Managing application data.

\- Processing student and bus information.

\- Managing pickup-stop information.

\- Creating and retrieving planning snapshots.

\- Generating baseline route plans.

\- Validating bus capacity and student assignments.

\- Reporting unassigned pickup groups.



\### Database

The database stores the operational information required for transportation planning, including student details, bus information, pickup locations and planning records.



\## 5. Implemented Features



\### 5.1 Student Management

\- Add and manage student records.

\- Associate students with pickup locations.

\- Maintain student information required for transportation planning.



\### 5.2 Bus Management

\- Register and manage buses.

\- Maintain bus identification and seating capacity.

\- Track available seating capacity during route allocation.



\### 5.3 Pickup Stop Management

\- Create and manage pickup stops.

\- Maintain geographical coordinates for pickup locations.

\- Associate students with their respective pickup stops.



\### 5.4 Planning Snapshots

Planning snapshots preserve a representation of operational transportation data at a particular point in time.



Implemented snapshot operations include:



\- Creating a planning snapshot.

\- Listing available snapshots.

\- Retrieving individual snapshots.



A snapshot captures relevant planning information such as student count, bus count and pickup-stop count.



\### 5.5 Baseline Route Generation



The current route-planning implementation generates baseline routes using a deterministic nearest-neighbour-based approach.



The baseline planning workflow:



1\. Retrieves available buses and pickup-stop information.

2\. Groups students according to their pickup locations.

3\. Considers available bus seating capacity.

4\. Assigns pickup groups to buses.

5\. Generates an ordered sequence of pickup stops.

6\. Calculates geographical distance using the Haversine formula.

7\. Identifies pickup groups that cannot be assigned.

8\. Performs independent validation of the generated plan.



\### 5.6 Capacity Validation



The system checks whether available buses have sufficient seating capacity for student pickup groups.



If a complete pickup group cannot be accommodated, the system reports the pickup stop as unassigned and provides a reason.



This prevents the system from silently ignoring students who cannot be allocated.



\### 5.7 Route Results



The route planner provides information including:



\- Assigned bus.

\- Number of pickup stops.

\- Number of allocated students.

\- Remaining seating capacity.

\- Bus utilization percentage.

\- Estimated geographical distance.

\- Ordered pickup-stop sequence.

\- Unassigned pickup groups and reasons.



\## 6. Current Route Optimization Approach



The current baseline implementation uses a deterministic nearest-neighbour-based approach.



\### Haversine Distance Formula



The Haversine formula is used to calculate the approximate geographical distance between two locations using latitude and longitude coordinates.



Formula:



a = sin²(Δφ/2) + cos(φ1) × cos(φ2) × sin²(Δλ/2)



c = 2 × atan2(√a, √(1-a))



d = R × c



Where:



\- d = Geographical distance.

\- R = Earth's radius (approximately 6371 km).

\- φ = Latitude in radians.

\- λ = Longitude in radians.



\*\*Current limitation:\*\* Haversine calculates straight-line geographical distance rather than actual road distance. The current baseline implementation does not incorporate live traffic conditions or traffic-aware travel times.



\## 7. Future Development and Optimization



The following improvements are planned as subsequent development stages.



\### Stage 1 – Advanced Vehicle Routing Optimization

\- Integrate Google OR-Tools.

\- Implement Capacitated Vehicle Routing Problem (CVRP).

\- Improve bus allocation and pickup-stop sequencing.

\- Consider bus capacity constraints during optimization.



\### Stage 2 – Actual Road Distance Integration

\- Integrate a road-routing service.

\- Calculate actual road distances.

\- Generate routes following available road networks.

\- Display routes geographically.



\### Stage 3 – Traffic-Aware Route Optimization

\- Integrate traffic-aware travel-time information.

\- Detect traffic congestion.

\- Compare shortest-distance and fastest-route alternatives.

\- Generate alternative routes when traffic affects the current route.



\### Stage 4 – Driver Approval Mechanism

\- Present alternative routes to the driver.

\- Display distance and estimated travel time.

\- Allow the driver to approve or reject an alternative.

\- Retain the shortest-distance route when the alternative is rejected.



\### Stage 5 – Dynamic Route Recalculation

\- Monitor changing traffic conditions.

\- Identify inefficient routes.

\- Generate alternative routes when necessary.

\- Request driver approval for route changes.



\## 8. Project Directory Structure



The project is organized into frontend and backend components.



```text

Bus\_Route\_Optimization/

│

├── backend/

│   ├── app/

│   │   ├── api/

│   │   ├── db/

│   │   ├── repositories/

│   │   ├── services/

│   │   ├── main.py

│   │   └── config.py

│   │

│   ├── tests/

│   └── requirements.txt

│

├── frontend/

│   ├── app/

│   ├── components/

│   ├── public/

│   ├── package.json

│   └── ...

│

├── .gitignore

└── README.md

```



\*Note: This is the documented high-level structure. Actual directory and file names should match the repository.\*



\## 9. Installation and Setup



\### Prerequisites



Ensure the following software is installed:



\- Python 3.10 or later.

\- Node.js and npm.

\- Git.

\- A supported database configured for the backend.



\### Step 1 – Clone the Repository



```bash

git clone https://github.com/Krithik-kb/Bus\_Route\_Optimization.git

```



Navigate into the project:



```bash

cd Bus\_Route\_Optimization

```



\### Step 2 – Set Up the Backend



Open a terminal and navigate to the backend:



```powershell

cd backend

```



Create a virtual environment:



```powershell

python -m venv venv

```



Activate the virtual environment:



```powershell

.\\venv\\Scripts\\Activate.ps1

```



Install the backend dependencies:



```powershell

pip install -r requirements.txt

```



Configure the required environment variables using the project's environment configuration and ensure the database connection is available.



\### Step 3 – Start the Backend Server



Run:



```powershell

uvicorn app.main:app --reload

```



The backend should be accessible at:



```text

http://127.0.0.1:8000

```



Access the interactive API documentation:



```text

http://127.0.0.1:8000/docs

```



\### Step 4 – Set Up the Frontend



Open another terminal.



Navigate to the frontend:



```powershell

cd frontend

```



Install the dependencies:



```powershell

npm install

```



Configure the frontend environment variables according to the project's environment configuration.



\### Step 5 – Start the Frontend



Run:



```powershell

npm run dev

```



Open the application:



```text

http://localhost:3000

```



The frontend and backend should both be running for the complete application workflow.



\## 10. API Endpoints



The backend exposes REST API endpoints for transportation planning.



\### Planning Snapshots



| Method | Endpoint | Description |

|---|---|---|

| GET | `/api/v1/snapshots` | Retrieve available snapshots |

| POST | `/api/v1/snapshots` | Create a planning snapshot |

| GET | `/api/v1/snapshots/{snapshot\_id}` | Retrieve a specific snapshot |



\### API Documentation



All registered endpoints can be explored through FastAPI Swagger documentation:



`http://127.0.0.1:8000/docs`



Other endpoint groups, including student, bus, pickup-stop and route-planning operations, can be explored through the interactive API documentation.



\## 11. Application Workflow



The general transportation planning workflow is:



1\. Start the backend and frontend servers.

2\. Open the RouteWise application.

3\. Add and manage school transportation information.

4\. Register buses and their seating capacities.

5\. Register students and assign pickup locations.

6\. Create and manage pickup stops.

7\. Capture a planning snapshot.

8\. Generate a baseline route plan using the available snapshot and operational information.

9\. Review bus allocations and pickup-stop sequences.

10\. Examine route distances and bus utilization.

11\. Review any unassigned pickup groups.

12\. Use the route results to evaluate transportation planning.



\## 12. Current Limitations



The current implementation is an initial baseline route-planning system.



The following capabilities are not yet implemented in the current baseline:



\- Live traffic integration.

\- Actual road-distance calculation.

\- Traffic-aware estimated arrival times.

\- Advanced CVRP optimization using OR-Tools.

\- Driver-approved alternative routing.

\- Dynamic traffic-based rerouting.



These capabilities are planned for subsequent development.



\## 13. Expected Outcome



The intended final system will provide an intelligent school bus route planning platform that considers both distance and travel time.



The optimization system will initially prioritize efficient road distance, evaluate traffic conditions, and propose faster alternatives when congestion affects the selected route.



Drivers will retain the ability to approve or reject suggested alternatives.



The overall objective is to improve transportation efficiency, reduce unnecessary travel, utilize available fleet capacity effectively and provide reliable school transportation planning.



\## 14. Repository



\*\*GitHub:\*\* https://github.com/Krithik-kb/Bus\_Route\_Optimization



\*\*Project Name:\*\* RouteWise – School Bus Route Optimization System



\*\*Project Type:\*\* Full-Stack Web Application



\*\*Backend:\*\* Python and FastAPI



\*\*Frontend:\*\* Next.js



\---



\*RouteWise – Making School Transportation Smarter, Safer and More Efficient.\*

