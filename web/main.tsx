import {createRoot} from 'react-dom/client';
import Catalog from './catalog';
import {site} from './site';
document.title=site.program;
createRoot(document.getElementById("root")!).render(<Catalog/>);
