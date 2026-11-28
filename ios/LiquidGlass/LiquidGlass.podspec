Pod::Spec.new do |s|
  s.name             = 'LiquidGlass'
  s.version          = '1.0.0'
  s.summary          = 'iOS 26 Liquid Glass background view (UIGlassEffect) for React Native, with a solid-colour fallback below iOS 26.'
  s.homepage         = 'https://example.com'
  s.license          = { :type => 'MIT' }
  s.author           = { 'MusicFree' => '' }
  s.source           = { :git => '', :tag => '1.0.0' }
  s.platform         = :ios, '15.1'
  s.source_files     = '*.{h,m}'
  s.dependency 'React-Core'
end
