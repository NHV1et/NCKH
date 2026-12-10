from web_scraper.export import Export

domain='http://php.testsparker.com'

result= Export(domain)
result.get_deep_features()
result.to_json()
