"""Lossless presentation of compiled acceleration and timing records; no calculations."""
import json
from database.timing_inventory import inspect_parameters, model_parameters

COMPONENTS = (
    ('period_days', 'Orbital period', 'day'), ('period_s', 'Spin period', 's'),
    ('period_derivative_s_s', 'Observed period derivative', 's/s'),
    ('shklovskii_s_s', 'Shklovskii contribution', 's/s'),
    ('gr_s_s', 'GR contribution', 's/s'),
    ('intrinsic_model_s_s', 'Intrinsic spin contribution', 's/s'),
    ('parallax_mas', 'Parallax', 'mas'), ('parallax_error_mas', 'Parallax uncertainty', 'mas'),
    ('distance_kpc', 'Distance used', 'kpc'), ('distance_method', 'Distance method', ''),
    ('uncertainty_method', 'Uncertainty method', ''),
)


def acceleration_details(canonical, aliases, reference, release, science_rows):
    results = []
    for method in ('binary', 'spin'):
        if release:
            matches = [row for row in science_rows if aliases.get(row['pulsar'], row['pulsar']) == canonical]
            for row in matches:
                prefix = method + '_'
                value = row.get(prefix + 'acceleration_mm_s_yr', '')
                status = row.get(prefix + 'status', '')
                if value == '' and not status:
                    continue
                raw = row.get(prefix + 'provenance_json', '')
                provenance = json.loads(raw) if raw else None
                results.append({'method':method, 'acceleration':value,
                    'uncertainty':row.get(prefix + 'uncertainty_mm_s_yr', ''), 'status':status,
                    'excluded':row.get('galactic_sample_excluded') == 'true',
                    'context':row.get('acceleration_context_json', ''), 'version':release['version'],
                    'components':[{'label':label, 'value':row[prefix + key], 'units':units}
                                  for key, label, units in COMPONENTS if row.get(prefix + key, '') != ''],
                    'position':recorded_position(row, method),
                    'provenance':provenance, 'provenance_raw':raw,
                    'provenance_display':json.dumps(provenance, indent=2, ensure_ascii=False) if provenance is not None else '',
                    'source':None})
        else:
            for row in reference[method]:
                if aliases.get(row['pulsar'], row['pulsar']) == canonical:
                    results.append({**row, 'method':method, 'status':'Published reference value',
                                    'components':[], 'provenance':reference['source'],
                                    'provenance_display':json.dumps(reference['source'], indent=2),
                                    'source':reference['source'], 'version':'Donlon v3', 'excluded':False})
    return results


def comparison_fields(record, parameters):
    if 'timing_file' not in record:
        return {key:[{'value':field['reported'], 'units':field.get('units'),
                      'note':' · '.join(str(field[k]) for k in ('role','source_column','note') if field.get(k))}]
                for key, field in record['fields'].items()}
    return {key:[{'value':hit['value_token'], 'units':'Native timing-file tokens',
                  'note':'Fit/error tokens: ' + (' '.join(hit['trailing_tokens']) or 'none'), 'line':hit['line']}
                 for hit in hits]
            for key, hits in inspect_parameters(record, model_parameters(record, parameters)).items() if hits}


def recorded_position(row, method):
    """Keep compiled native coordinates, frame and epoch together without transforms."""
    labels = (('sky_lon_deg','Longitude / right ascension','deg'),
              ('sky_lat_deg','Latitude / declination','deg'),
              ('sky_frame','Reference frame',''), ('sky_epoch_mjd','Position epoch','MJD'),
              ('sky_epoch_timescale','Epoch time coordinate',''))
    return [{'label':label,'value':row[method+'_'+key],'units':units}
            for key,label,units in labels if row.get(method+'_'+key,'') != '']


def matching_fit_number(provenance, records):
    """Link only a complete, exact fit identity; partial names are insufficient."""
    if not isinstance(provenance, dict) or not isinstance(provenance.get('fit'), dict):
        return None
    fit = provenance['fit']
    keys = ('path','sha256','source') if 'path' in fit else (
        'publication','artifact_url','table','column','transcription_sha256')
    if not all(key in fit for key in keys):
        return None
    matches = [index for index,record in enumerate(records,1) if all(fit[key]==record.get(key) for key in keys)]
    return matches[0] if len(matches)==1 else None


def recorded_joint_intervals(summary, canonical, aliases, estimate):
    """Present stored intervals only for the exact fit recorded by the acceleration."""
    matches = [methods for name,methods in summary.get('estimates',{}).items()
               if aliases.get(name,name)==canonical]
    if len(matches)!=1 or estimate['method'] not in matches[0]:
        return None
    record = matches[0][estimate['method']]
    if record.get('intervals') or record.get('intervals_95'):
        fit = (estimate.get('provenance') or {}).get('fit')
        keys = ('path','sha256','source') if isinstance(fit,dict) and 'path' in fit else (
            'publication','artifact_url','table','column','transcription_sha256')
        if not isinstance(fit,dict) or not all(key in fit for key in keys) or record.get('fit')!=fit:
            return {'status':'Source-fit mismatch; interval values are not attached to this estimate.', 'groups':[]}
    groups = []
    for field, quantiles in (('intervals','interval_quantiles'),('intervals_95','interval_quantiles_95')):
        if record.get(field) and summary.get(quantiles):
            if any(not isinstance(values,list) or len(values)!=len(summary[quantiles])
                   for values in record[field].values()):
                return {'status':'Stored interval layout does not match its quantile labels.', 'groups':[]}
            groups.append({'quantiles':summary[quantiles], 'rows':record[field]})
    return {'status':record.get('status','Not supplied'), 'reason':record.get('reason',''),
            'model':summary.get('model',''), 'groups':groups,
            'record_display':json.dumps(record,indent=2,ensure_ascii=False)}
