import { useState } from 'react';
import {
    Box,
    Button,
    Typography,
    CircularProgress,
    Paper,
} from '@mui/material';
import axios from 'axios';


const endpointMapping = {
    'Notion': 'notion',
    'Airtable': 'airtable',
    'Hubspot': 'hubspot',
};

export const DataForm = ({ integrationType, credentials }) => {
    const [loadedData, setLoadedData] = useState(null);
    const [loading, setLoading] = useState(false);
    const endpoint = endpointMapping[integrationType];

    const handleLoad = async () => {
        try {
            setLoading(true);
            const formData = new FormData();
            formData.append('credentials', JSON.stringify(credentials));
            const response = await axios.post(`http://localhost:8000/integrations/${endpoint}/load`, formData);
            const data = response.data;
            console.log("Fetched HubSpot data:", data);
            setLoadedData(data);
        } catch (e) {
            alert(e?.response?.data?.detail || "Error loading data");
        } finally {
            setLoading(false);
        }
    }

    return (
        <Box display='flex' justifyContent='center' alignItems='center' flexDirection='column' width='100%'>
            <Box display='flex' flexDirection='column' alignItems='center' width='100%'>
            <Button
                onClick={handleLoad}
                sx={{ mt: 2 }}
                variant='contained'
                disabled={loading}
            >
                {loading ? <CircularProgress size={20} /> : 'Load Data'}
            </Button>

            {loadedData && loadedData.length > 0 && (
                <Box sx={{ mt: 3, width: '100%' }}>
                    <Typography variant='h6' align='center'>
                        Loaded HubSpot Contacts
                    </Typography>

                    {loadedData.map((item, index) => (
                        <Paper key={index} sx={{ p: 2, mt: 2, borderRadius: 2, boxShadow: 2 }}>
                            <Typography><strong>Name:</strong> {item.name}</Typography>
                            <Typography><strong>Type:</strong> {item.type}</Typography>
                            <Typography><strong>Created At:</strong> {new Date(item.creation_time).toLocaleString()}</Typography>
                            <Typography><strong>Last Modified:</strong> {new Date(item.last_modified_time).toLocaleString()}</Typography>
                            <Typography><strong>ID:</strong> {item.id}</Typography>
                        </Paper>
                    ))}
                </Box>
            )}

            {!loadedData && !loading && (
                <Typography sx={{ mt: 2 }} color='text.secondary'>
                    Click "Load Data" to fetch HubSpot items.
                </Typography>
            )}
        </Box>
        </Box>
    );
}
